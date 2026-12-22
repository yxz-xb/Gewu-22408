# -*- coding: utf-8 -*-
"""RAG 检索：对真题题库、精讲视频、教研知识点与用户笔记/错题本建立向量索引。

- 可插拔 Embedding：配置 EMBEDDING_BASE_URL + EMBEDDING_API_KEY 时调用 OpenAI 兼容
  `/embeddings` 接口（EMBEDDING_PROVIDER=auto|api）；否则退回本地特征哈希向量（512 维），
  无需外部向量数据库即可离线运行；远程接口异常时自动降级到哈希向量并计数
- 混合检索：向量余弦相似度 + 查询词覆盖度（词法分）加权融合，再做标题命中/覆盖度启发式重排
- 全局索引首次使用时懒加载（并发拉取目录），驻留进程内存；可按 TTL 或管理员变更后失效
- 用户私有文档（笔记、错题本）在每次问答时按需向量化并参与检索，不落全局索引
"""
from __future__ import annotations

import asyncio
import hashlib
import math
import re
import time
from collections import Counter
from typing import Any

import httpx

from . import metrics
from .catalog import catalog
from .config import settings
from .knowledge import KNOWLEDGE

_EMBED_DIM = 512
_ASCII_RE = re.compile(r"[a-z0-9]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")

_INDEX_LOCK = asyncio.Lock()
_INDEX: dict[str, Any] = {"built_at": 0.0, "docs": [], "embedding": {}}
_TTL_SECONDS = 3600.0

_TYPE_BOOST = {"knowledge": 1.06, "video": 1.02, "question": 1.0, "note": 1.12, "wrong": 1.10}
_TYPE_LABEL = {"knowledge": "知识点", "video": "视频", "question": "真题", "note": "笔记", "wrong": "错题"}


def _tokenize(text: str) -> dict[str, float]:
    low = (text or "").lower()
    tokens: dict[str, float] = {}

    def add(tok: str, weight: float = 1.0) -> None:
        if not tok:
            return
        tokens[tok] = tokens.get(tok, 0.0) + weight

    for m in _ASCII_RE.finditer(low):
        w = m.group(0)
        if len(w) >= 2 and w not in {"the", "and", "for", "with", "that", "this", "from", "are", "is"}:
            add("w:" + w, 1.4)
    for m in _CJK_RE.finditer(low):
        seg = m.group(0)
        for ch in seg:
            add("c:" + ch, 0.35)
        for i in range(len(seg) - 1):
            add("b:" + seg[i:i + 2], 1.6)
    return tokens


def embed(text: str) -> list[float]:
    """本地特征哈希 Embedding（离线兜底，确定性、无需外部服务）。"""
    vec = [0.0] * _EMBED_DIM
    for tok, weight in _tokenize(text).items():
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest[:4], "big")
        sign = 1.0 if (digest[4] & 1) else -1.0
        vec[h % _EMBED_DIM] += sign * weight
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-9:
        return vec
    return [v / norm for v in vec]


# ------------------------------------------------------------------ embeddings provider

def embedding_mode() -> str:
    """当前生效的 Embedding 提供方：api（远程 Embedding）或 hash（本地特征哈希）。"""
    provider = (settings.embedding_provider or "auto").strip().lower()
    configured = bool(settings.embedding_base_url and settings.embedding_api_key)
    if provider == "hash":
        return "hash"
    if provider == "api":
        return "api" if configured else "hash"
    return "api" if configured else "hash"


def _active_dim() -> int:
    docs = _INDEX.get("docs") or []
    if docs and docs[0].get("vector"):
        return len(docs[0]["vector"])
    return _EMBED_DIM


def embedding_summary() -> dict:
    idx = _INDEX.get("embedding") or {}
    mode = idx.get("mode") or embedding_mode()
    return {
        "provider": mode,
        "configured": (settings.embedding_provider or "auto").lower(),
        "model": idx.get("model") or (settings.embedding_model if mode == "api" else "feature-hash-512"),
        "dim": idx.get("dim") or _active_dim(),
        "hybridAlpha": settings.rag_hybrid_alpha,
        "rerank": bool(settings.rag_rerank),
    }


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-9:
        return vec
    return [v / norm for v in vec]


async def _api_embeddings(texts: list[str]) -> list[list[float]]:
    """调用 OpenAI 兼容 `/embeddings` 接口，按批提交并做 L2 归一化。"""
    url = settings.embedding_base_url.rstrip("/") + "/embeddings"
    headers = {"Content-Type": "application/json"}
    if settings.embedding_api_key:
        headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
    out: list[list[float]] = []
    batch_size = max(1, settings.embedding_batch_size)
    async with httpx.AsyncClient(timeout=settings.embedding_timeout) as client:
        for i in range(0, len(texts), batch_size):
            chunk = [(t or "")[:4000] for t in texts[i:i + batch_size]]
            resp = await client.post(
                url, headers=headers,
                json={"model": settings.embedding_model, "input": chunk},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"embedding api status {resp.status_code}")
            data = resp.json()
            rows = data.get("data") if isinstance(data, dict) else None
            if not isinstance(rows, list) or len(rows) != len(chunk):
                raise RuntimeError("embedding api invalid response")
            # 部分网关会乱序返回，按 index 排序（没有 index 时按原顺序）
            if all(isinstance(r, dict) and isinstance(r.get("index"), int) for r in rows):
                rows = sorted(rows, key=lambda r: r["index"])
            for row in rows:
                vec = row.get("embedding") if isinstance(row, dict) else None
                if not isinstance(vec, list) or not vec:
                    raise RuntimeError("embedding api empty vector")
                out.append(_normalize([float(x) for x in vec]))
    return out


async def _embed_docs(texts: list[str], mode: str) -> tuple[list[list[float]], str]:
    """按指定模式批量向量化；远程失败时整体降级到哈希，保证同一索引维度一致。"""
    if mode == "api":
        try:
            vectors = await _api_embeddings(texts)
            return [_normalize(v) for v in vectors], "api"
        except Exception:
            metrics.inc("embedding_fallback_total")
    return await asyncio.to_thread(lambda: [embed(t) for t in texts]), "hash"


def _dot(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def _doc(doc_id: str, doc_type: str, title: str, text: str, url: str, subject: str = "", extra: dict | None = None) -> dict:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    meta = {"id": doc_id, "type": doc_type, "typeLabel": _TYPE_LABEL.get(doc_type, doc_type),
            "title": title[:120], "url": url, "subject": subject,
            "snippet": cleaned[:180], "text": cleaned[:900]}
    if extra:
        meta.update(extra)
    return meta


def _build_docs(papers: list[dict], videos: list[dict]) -> list[dict]:
    docs: list[dict] = []

    # 1) 教研知识库
    for k in KNOWLEDGE:
        url = f"/videos/{k['videoId']}" if k.get("videoId") else "/ai"
        text = " ".join([
            k.get("title", ""), k.get("definition", ""), " ".join(k.get("points") or []),
            k.get("example", ""), k.get("pitfall", ""), " ".join(k.get("keywords") or []),
        ])
        docs.append(_doc(f"knowledge:{k['id']}", "knowledge", k.get("title", "知识点讲解"), text, url,
                         k.get("subject", ""), {"knowledgeId": k["id"]}))

    # 2) 精选精讲视频
    for v in videos:
        scenes_text = " ".join((s.get("title", "") + " " + s.get("narration", "")) for s in (v.get("scenes") or [])[:6])
        text = " ".join([v.get("title", ""), v.get("summary", ""), scenes_text, " ".join(v.get("tags") or [])])
        docs.append(_doc(f"video:{v.get('id')}", "video", v.get("title", "视频精讲"),
                         text, f"/videos/{v.get('id')}", v.get("subject", ""),
                         {"videoId": v.get("id"), "subSubjectName": v.get("subSubjectName", "")}))

    # 3) 历年真题（题干 + 选项 + 考点；答案与解析用于补充检索文本）
    for paper in papers:
        pid = paper.get("id")
        if not pid:
            continue
        full = paper.get("_full") or {}
        paper_title = paper.get("shortTitle") or paper.get("title") or pid
        subject = paper.get("subject", "")
        for q in full.get("questions") or []:
            qid = q.get("id")
            if not qid:
                continue
            opts = " ".join(str(o.get("text") or "") for o in (q.get("options") or [])[:4])
            explanation = q.get("explanation") or {}
            exp_text = " ".join(str(explanation.get(k) or "") for k in ("approach", "process", "pitfalls"))
            stem = q.get("stem") or ""
            text = " ".join([
                paper_title, q.get("section") or "", q.get("module") or "", stem, opts,
                " ".join(q.get("knowledgePoints") or []), str(q.get("answer") or "")[:40], exp_text[:260],
            ])
            number = q.get("number")
            head = f"第 {number} 题 " if number else ""
            title = f"{paper_title} · {head}{stem[:40] or q.get('module') or '真题'}"
            docs.append(_doc(
                f"question:{pid}:{qid}", "question", title, text,
                f"/papers/{pid}/practice?mode=single&q={qid}", subject,
                {"paperId": pid, "questionId": qid, "questionType": q.get("type", ""),
                 "difficulty": q.get("difficulty", ""),
                 "knowledgePoints": (q.get("knowledgePoints") or [])[:4]},
            ))
    return docs


def _attach_hash_vectors(docs: list[dict]) -> list[dict]:
    for d in docs:
        d["vector"] = embed(d["title"] + " " + d["text"])
    return docs


def _build_docs_with_vectors(papers: list[dict], videos: list[dict]) -> list[dict]:
    return _attach_hash_vectors(_build_docs(papers, videos))


def build_user_docs(notes: list[dict] | None = None, wrongs: list[dict] | None = None, *, attach_vectors: bool = True) -> list[dict]:
    """把当前用户的笔记与错题本转换为可检索文档（按需构建，不进入全局索引）。"""
    docs: list[dict] = []
    for n in notes or []:
        nid = n.get("id")
        if not nid:
            continue
        text = " ".join([
            n.get("title", ""), " ".join(n.get("tags") or []), (n.get("content") or "")[:700],
        ])
        docs.append(_doc(
            f"note:{nid}", "note", f"笔记 · {n.get('title', '未命名笔记')}", text,
            f"/notes?open={nid}", n.get("subject", ""),
            {"noteId": nid, "tags": (n.get("tags") or [])[:4]},
        ))
    for w in wrongs or []:
        qid = w.get("questionId")
        if not qid:
            continue
        stem = w.get("stem") or ""
        explanation = w.get("explanation") or {}
        exp_text = " ".join(str(explanation.get(k) or "") for k in ("approach", "process", "pitfalls"))
        text = " ".join([
            w.get("paperTitle", ""), w.get("module", ""), stem,
            " ".join(w.get("knowledgePoints") or []), w.get("note", ""),
            str(w.get("correctAnswer") or "")[:40], exp_text[:220],
        ])
        docs.append(_doc(
            f"wrong:{qid}", "wrong", f"错题 · {stem[:44] or qid}", text,
            f"/wrongs/{qid}/redo", w.get("subject", ""),
            {"paperId": w.get("paperId", ""), "questionId": qid,
             "knowledgePoints": (w.get("knowledgePoints") or [])[:4]},
        ))
    if attach_vectors:
        _attach_hash_vectors(docs)
    return docs


async def prepare_user_docs(notes: list[dict] | None = None, wrongs: list[dict] | None = None) -> list[dict]:
    """构建用户私有文档并按当前索引的 Embedding 提供方向量化（远程失败自动退回哈希）。"""
    docs = build_user_docs(notes, wrongs, attach_vectors=False)
    if not docs:
        return []
    idx_mode = (_INDEX.get("embedding") or {}).get("mode") or embedding_mode()
    texts = [d["title"] + " " + d["text"] for d in docs]
    vectors, _ = await _embed_docs(texts, idx_mode if embedding_mode() == "api" else "hash")
    for d, vec in zip(docs, vectors):
        d["vector"] = vec
    return docs


def invalidate() -> None:
    """清空索引，下次检索时重建（内容变更后调用）。"""
    _INDEX["docs"] = []
    _INDEX["built_at"] = 0.0
    _INDEX["embedding"] = {}


async def _ensure_index(force: bool = False) -> list[dict]:
    if not force and _INDEX["docs"] and time.time() - _INDEX["built_at"] < _TTL_SECONDS:
        return _INDEX["docs"]
    async with _INDEX_LOCK:
        if not force and _INDEX["docs"] and time.time() - _INDEX["built_at"] < _TTL_SECONDS:
            return _INDEX["docs"]
        papers_raw = await catalog.papers()
        items = papers_raw.get("items") or papers_raw.get("papers") or []
        sem = asyncio.Semaphore(8)

        async def load_paper(it: dict) -> dict:
            pid = it.get("id")
            if not pid:
                return {}
            async with sem:
                full = None
                try:
                    full = await catalog.paper_full(pid)
                except Exception:
                    try:
                        full = await catalog.paper(pid)
                    except Exception:
                        full = {}
            return {**it, "_full": full or {}}

        papers = [p for p in await asyncio.gather(*(load_paper(it) for it in items)) if p]
        try:
            videos = await catalog.videos()
        except Exception:
            videos = []
        # 文档构建是 CPU 操作放到线程池；向量化按配置走远程 Embedding 或本地哈希
        docs = await asyncio.to_thread(_build_docs, papers, videos)
        mode = embedding_mode()
        if mode == "api" and docs:
            texts = [d["title"] + " " + d["text"] for d in docs]
            vectors, used_mode = await _embed_docs(texts, "api")
            for d, vec in zip(docs, vectors):
                d["vector"] = vec
        else:
            used_mode = "hash"
            docs = await asyncio.to_thread(_attach_hash_vectors, docs)
        _INDEX["docs"] = docs
        _INDEX["built_at"] = time.time()
        _INDEX["embedding"] = {
            "mode": used_mode,
            "model": settings.embedding_model if used_mode == "api" else "feature-hash-512",
            "dim": len(docs[0]["vector"]) if docs else _EMBED_DIM,
        }
        return docs


def _lexical_score(q_tokens: dict[str, float], d: dict) -> tuple[float, float]:
    """词法相关度：查询词覆盖度 + 词频饱和；返回 (lexical 0..1, title命中 0..1)。"""
    if not q_tokens:
        return 0.0, 0.0
    d_tokens = _tokenize(d.get("title", "") + " " + d.get("text", ""))
    if not d_tokens:
        return 0.0, 0.0
    total = sum(q_tokens.values()) or 1.0
    matched = sum(w for tok, w in q_tokens.items() if d_tokens.get(tok, 0) > 0)
    coverage = matched / total
    tf_bonus = sum(min(1.0, d_tokens.get(tok, 0) / 3.0) * w for tok, w in q_tokens.items()) / total
    lexical = 0.7 * coverage + 0.3 * tf_bonus
    title_low = (d.get("title") or "").lower()
    title_tokens = [tok for tok in q_tokens if tok.startswith(("b:", "w:"))]
    if title_tokens:
        title_hits = sum(1 for tok in title_tokens if tok[2:] in title_low)
        title_bonus = title_hits / len(title_tokens)
    else:
        title_bonus = 0.0
    return min(1.0, lexical), min(1.0, title_bonus)


def _rank(
    qvec: list[float],
    k: int,
    subject: str | None,
    min_score: float,
    docs: list[dict],
    user_docs: list[dict],
    query: str = "",
) -> list[dict]:
    """同步混合检索 + 启发式重排（在 to_thread 中执行）。

    - 第一阶段：向量余弦相似度（向量维度不一致时置 0，靠词法分兜底）
    - 第二阶段：Top 候选池计算查询词覆盖度，按 alpha 融合向量分与词法分
    - 第三阶段（RAG_RERANK=true）：标题命中、覆盖度与内容类型做启发式重排
    """
    candidates = list(docs) + list(user_docs)
    q_tokens = _tokenize(query) if query else {}
    alpha = settings.rag_hybrid_alpha if query else 1.0
    prelim: list[tuple[float, float, dict]] = []
    for d in candidates:
        if subject and d.get("subject") and d.get("subject") != subject:
            continue
        vec = d.get("vector")
        if vec is None:
            vec = embed(d.get("title", "") + " " + d.get("text", ""))
            d["vector"] = vec
        vscore = max(0.0, _dot(qvec, vec))
        boost = _TYPE_BOOST.get(d.get("type", ""), 1.0)
        prelim.append((vscore * boost, vscore, d))
    prelim.sort(key=lambda x: x[0], reverse=True)
    pool = prelim[:max(60, k * 15)] if query else prelim

    scored: list[tuple[float, dict]] = []
    for base_score, vscore, d in pool:
        if query:
            lexical, title_bonus = _lexical_score(q_tokens, d)
            combined = alpha * vscore + (1.0 - alpha) * lexical
            score = combined * _TYPE_BOOST.get(d.get("type", ""), 1.0)
            if settings.rag_rerank:
                rerank = 1.0 + 0.12 * title_bonus + 0.06 * lexical
                if d.get("type") in ("knowledge", "note", "wrong"):
                    rerank += 0.03
                score *= rerank
        else:
            score = base_score
        if score >= min_score:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked: list[dict] = []
    seen: set[str] = set()
    for score, d in scored:
        doc_id = d.get("id", "")
        if doc_id in seen:
            continue
        seen.add(doc_id)
        item = {
            "id": doc_id, "type": d["type"], "typeLabel": d.get("typeLabel", _TYPE_LABEL.get(d["type"], d["type"])),
            "title": d["title"], "snippet": d["snippet"], "url": d["url"],
            "subject": d.get("subject", ""), "score": round(score, 3),
        }
        for key in ("paperId", "questionId", "videoId", "noteId", "knowledgePoints", "difficulty"):
            if key in d:
                item[key] = d[key]
        picked.append(item)
        if len(picked) >= k:
            break
    return picked


async def embed_query(query: str) -> tuple[list[float], str]:
    """按索引实际使用的提供方向量化查询；远程失败时回退哈希并计数。"""
    idx_mode = (_INDEX.get("embedding") or {}).get("mode") or embedding_mode()
    if idx_mode == "api" and embedding_mode() == "api":
        try:
            vecs = await _api_embeddings([query])
            return vecs[0], "api"
        except Exception:
            metrics.inc("embedding_fallback_total")
    vec = await asyncio.to_thread(embed, query)
    return vec, "hash"


async def retrieve(
    query: str,
    k: int = 4,
    subject: str | None = None,
    min_score: float = 0.12,
    user_docs: list[dict] | None = None,
) -> list[dict]:
    """检索与问题最相关的真题/视频/知识点/笔记/错题，返回带摘要与链接的来源列表。"""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        docs = await _ensure_index()
    except Exception:
        docs = []
    if not docs and not user_docs:
        return []
    qvec, _mode = await embed_query(query)
    return await asyncio.to_thread(_rank, qvec, k, subject, min_score, docs, list(user_docs or []), query)


def rank_docs(query: str, docs: list[dict], k: int = 5, subject: str | None = None, min_score: float = 0.05) -> list[dict]:
    """对给定文档列表做同步混合检索（供评测脚本与单元测试使用，不触发全局索引）。"""
    for d in docs:
        if d.get("vector") is None:
            d["vector"] = embed(d.get("title", "") + " " + d.get("text", ""))
    return _rank(embed(query), k, subject, min_score, docs, [], query)


async def warm(force: bool = True) -> dict:
    """预热/重建索引并返回统计信息。"""
    started = time.time()
    docs = await _ensure_index(force=force)
    stats = index_stats()
    stats["buildMs"] = round((time.time() - started) * 1000, 1)
    stats["docs"] = len(docs)
    return stats


def index_stats() -> dict:
    docs = _INDEX["docs"]
    by_type = Counter(d.get("type", "") for d in docs)
    emb = embedding_summary()
    return {
        "built": bool(docs), "docs": len(docs), "dim": emb["dim"],
        "builtAt": _INDEX["built_at"], "ttlSeconds": _TTL_SECONDS,
        "byType": dict(by_type),
        "embedding": emb,
    }
