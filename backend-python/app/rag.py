# -*- coding: utf-8 -*-
"""轻量 RAG 检索：对真题题库、精讲视频、教研知识点与用户笔记/错题本建立本地哈希向量索引。

- 无需外部向量数据库：使用特征哈希（feature hashing）把中文二元组/英文词映射为固定维度向量并 L2 归一化
- 检索使用余弦相似度 + 文档类型加权，返回可引用的来源（题目/视频/知识点/笔记/错题链接与摘要）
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

from .catalog import catalog
from .knowledge import KNOWLEDGE

_EMBED_DIM = 512
_ASCII_RE = re.compile(r"[a-z0-9]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")

_INDEX_LOCK = asyncio.Lock()
_INDEX: dict[str, Any] = {"built_at": 0.0, "docs": []}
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


def _dot(a: list[float], b: list[float]) -> float:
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


def build_user_docs(notes: list[dict] | None = None, wrongs: list[dict] | None = None) -> list[dict]:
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
    for d in docs:
        d["vector"] = embed(d["title"] + " " + d["text"])
    return docs


def invalidate() -> None:
    """清空索引，下次检索时重建（内容变更后调用）。"""
    _INDEX["docs"] = []
    _INDEX["built_at"] = 0.0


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
        # 构建文档 + 向量化是 CPU 密集操作，放到线程池执行，避免阻塞事件循环
        docs = await asyncio.to_thread(_build_docs_with_vectors, papers, videos)
        _INDEX["docs"] = docs
        _INDEX["built_at"] = time.time()
        return docs


def _build_docs_with_vectors(papers: list[dict], videos: list[dict]) -> list[dict]:
    docs = _build_docs(papers, videos)
    for d in docs:
        d["vector"] = embed(d["title"] + " " + d["text"])
    return docs


def _rank(
    qvec: list[float],
    k: int,
    subject: str | None,
    min_score: float,
    docs: list[dict],
    user_docs: list[dict],
) -> list[dict]:
    """同步余弦检索（在 to_thread 中执行）：为缺失向量的文档补算向量并按分数排序。"""
    candidates = list(docs) + list(user_docs)
    scored: list[tuple[float, dict]] = []
    for d in candidates:
        if subject and d.get("subject") and d.get("subject") != subject:
            continue
        vec = d.get("vector")
        if vec is None:
            vec = embed(d.get("title", "") + " " + d.get("text", ""))
            d["vector"] = vec
        score = _dot(qvec, vec) * _TYPE_BOOST.get(d.get("type", ""), 1.0)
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


async def retrieve(
    query: str,
    k: int = 4,
    subject: str | None = None,
    min_score: float = 0.12,
    user_docs: list[dict] | None = None,
) -> list[dict]:
    """检索与问题最相关的真题/视频/知识点/笔记/错题，返回带摘要与链接的来源列表。

    向量化与 2800×512 点积属于 CPU 计算，统一在后台线程里完成，不阻塞事件循环。
    """
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        docs = await _ensure_index()
    except Exception:
        docs = []
    if not docs and not user_docs:
        return []
    qvec = await asyncio.to_thread(embed, query)
    return await asyncio.to_thread(_rank, qvec, k, subject, min_score, docs, list(user_docs or []))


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
    return {
        "built": bool(docs), "docs": len(docs), "dim": _EMBED_DIM,
        "builtAt": _INDEX["built_at"], "ttlSeconds": _TTL_SECONDS,
        "byType": dict(by_type),
    }
