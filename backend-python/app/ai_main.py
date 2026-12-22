# -*- coding: utf-8 -*-
"""格物 22408 · Python AI 服务（仅负责 RAG 检索、大模型问答与会话、AI 观测）。

- 只监听内部网络，所有接口以 /internal/ai/* 暴露，并校验 X-Internal-Key
- 核心业务（账号、学习数据、内容目录、管理后台）与前端托管由 Java 服务承担；
  本服务通过 Java 内部接口读取学习上下文与内容目录，会话记录写入共享 Redis
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import ai_engine
from . import ai_guard
from . import ai_observability
from . import metrics
from . import rag
from . import rag_eval
from .catalog import catalog
from .config import settings
from .store import store
from .utils import new_id, now_iso

logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("yantu.ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.is_production:
        problems = settings.production_problems()
        if problems:
            for p in problems:
                logger.error("生产配置不允许：%s", p)
            raise RuntimeError("APP_ENV=production 但配置不安全：" + "；".join(problems))
    ok = await store.ping()
    print(f"[yantu22408-ai] redis={'ok' if ok else 'unreachable'} mode={'memory' if store.is_memory else 'redis'} "
          f"java={settings.java_base_url} llm={'custom' if settings.llm_api_key else ('free' if settings.free_llm_enabled else 'local')}")
    yield
    await catalog.aclose()
    await store.close()


app = FastAPI(
    title="格物 22408 · AI 服务",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{4,64}$")


@app.middleware("http")
async def internal_guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/internal/"):
        key = (request.headers.get("x-internal-key") or "").strip()
        expected = settings.internal_key or ""
        if not expected or not hmac.compare_digest(key, expected):
            return JSONResponse({"detail": "需要内部密钥"}, status_code=403)
    started = time.time()
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    incoming_id = (request.headers.get("X-Request-ID") or "").strip()
    request_id = incoming_id if _REQUEST_ID_RE.match(incoming_id) else new_id("req", 10)
    response.headers.setdefault("X-Request-ID", request_id)
    if path.startswith("/internal/"):
        elapsed = (time.time() - started) * 1000
        log = logger.warning if elapsed > 1000 else logger.info
        log("[%s] %s %s -> %s %.0fms", request_id, request.method, path, response.status_code, elapsed)
    return response


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "UP", "service": "yantu22408-ai"}


# ================================================================== sessions helpers

def k_ai_sessions(uid: str) -> str:
    return f"u:{uid}:ai:sessions"


def k_ai_messages(uid: str, sid: str) -> str:
    return f"u:{uid}:ai:messages:{sid}"


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk_text(text: str, size: int = 48) -> list[str]:
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


# ================================================================== models

class InternalChatIn(BaseModel):
    userId: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    sessionId: str | None = Field(default=None, max_length=64)
    provider: str | None = Field(default="auto", max_length=32)


# ================================================================== status / word lookup / observability

@app.get("/internal/ai/status")
async def ai_status() -> dict:
    return {
        "provider": ai_engine.provider_summary(),
        "configured": bool(settings.llm_api_key),
        "freeEnabled": settings.free_llm_enabled,
        "mode": "llm" if settings.llm_api_key else ("free-llm" if settings.free_llm_enabled else "local"),
        "notice": ai_guard.AI_GENERATED_NOTICE,
        "promptVersion": ai_engine.PROMPT_VERSION,
        "contentModeration": settings.ai_content_moderation,
        "rag": rag.index_stats(),
        "freeLlm": settings.free_llm_enabled,
        "aiProvider": ai_engine.provider_summary(),
    }


@app.get("/internal/ai/word-lookup")
async def ai_word_lookup(word: str = Query(default="")) -> dict:
    common = await ai_engine.lookup_common_meaning(word)
    fallback = ai_engine.lookup_word_fallback(word)
    return {"common": common, "fallback": fallback}


@app.get("/internal/ai/observability")
async def ai_observability_view(recent: int = 20) -> dict:
    limit = max(1, min(recent, 60))
    out = ai_observability.snapshot(recent_limit=limit)
    out["promptVersion"] = ai_engine.PROMPT_VERSION
    out["embedding"] = rag.embedding_summary()
    return out


@app.get("/internal/ai/overview")
async def ai_overview() -> dict:
    return {"rag": rag.index_stats(), "ai": ai_observability.snapshot(recent_limit=8)}


# ================================================================== RAG ops

@app.post("/internal/ai/rag/rebuild")
async def ai_rag_rebuild() -> dict:
    rag.invalidate()
    catalog.invalidate()
    stats = await rag.warm(force=True)
    return {"stats": stats}


@app.post("/internal/ai/rag/invalidate")
async def ai_rag_invalidate() -> dict:
    rag.invalidate()
    catalog.invalidate()
    return {"ok": True}


@app.get("/internal/ai/rag/query")
async def ai_rag_query(q: str, k: int = 5) -> dict:
    kk = max(1, min(k, 10))
    docs = await rag.retrieve(q, k=kk)
    return {"query": q, "items": docs, "stats": rag.index_stats()}


@app.post("/internal/ai/rag/eval")
async def ai_rag_eval() -> dict:
    return await rag_eval.evaluate(k=5)


# ================================================================== AI chat

async def _build_context(user_id: str, message: str) -> dict:
    ctx = await catalog.context(user_id)
    if any(k in message for k in ["择校", "院校", "学校", "报考", "复试线", "大学", "985", "211", "双非"]):
        hits: list[dict] = []
        if "985" in message:
            hits = (await catalog.schools(level="985", sort="score_desc")).get("items", [])[:5]
        elif "211" in message:
            hits = (await catalog.schools(level="211", sort="score_desc")).get("items", [])[:5]
        elif "双非" in message:
            hits = (await catalog.schools(level="双非", sort="score_desc")).get("items", [])[:5]
        else:
            try:
                hits = (await catalog.search(message)).get("schools", [])
                if not hits:
                    for token in re.findall(r"[\u4e00-\u9fff]{2,8}", message):
                        res = await catalog.schools(keyword=token)
                        if res.get("items"):
                            hits = res["items"][:5]
                            break
            except HTTPException:
                hits = []
        ctx["schoolHits"] = [
            {k: s.get(k) for k in ("id", "name", "province", "level", "tier", "program", "score2026", "csRating")}
            for s in hits
        ]
    return ctx


async def _retrieve_rag(user_id: str, message: str) -> tuple[list[dict], list[dict]]:
    rag_started = time.time()
    rag_docs: list[dict] = []
    try:
        user_docs: list[dict] = []
        try:
            corpus = await catalog.corpus(user_id)
            user_notes = corpus.get("notes") or []
            user_wrongs = corpus.get("wrongs") or []
            user_docs = await rag.prepare_user_docs(user_notes[:80], user_wrongs[:120])
        except Exception:
            user_docs = []
        rag_docs = await rag.retrieve(message, k=5, user_docs=user_docs)
    except Exception:
        rag_docs = []
    metrics.inc("rag_queries_total")
    metrics.inc("rag_latency_ms_total", round((time.time() - rag_started) * 1000, 1))
    if rag_docs:
        metrics.inc("rag_hits_total")
    return rag_docs, []


async def _prepare_chat(body: InternalChatIn) -> tuple[str, dict, list[dict], str, dict, list[dict], list[dict]]:
    if settings.ai_content_moderation:
        message, guard_error = ai_guard.check_user_message(body.message)
        if guard_error:
            raise HTTPException(status_code=400, detail=guard_error)
    else:
        message = ai_guard.sanitize_input(body.message)
    if not message:
        raise HTTPException(status_code=400, detail="请输入你的问题")
    if len(message) > 2000:
        raise HTTPException(status_code=400, detail="问题过长，请精简到 2000 字以内")
    uid = body.userId
    try:
        ctx = await _build_context(uid, message)
    except HTTPException as exc:
        if exc.status_code == 503:
            raise HTTPException(status_code=503, detail="核心学习数据服务暂不可用，请稍后重试")
        raise
    rag_docs, _ = await _retrieve_rag(uid, message)

    session_id = body.sessionId
    sessions_key = k_ai_sessions(uid)
    session = await store.hget_json(sessions_key, session_id) if session_id else None
    if not session:
        session_id = new_id("ai", 10)
        session = {
            "id": session_id, "title": message[:22] + ("…" if len(message) > 22 else ""),
            "createdAt": now_iso(), "updatedAt": now_iso(), "preview": "",
        }
        await store.hset_json(sessions_key, session_id, session)
    msg_key = k_ai_messages(uid, session_id)
    history = await store.lrange_json(msg_key, -12, -1)
    return message, ctx, rag_docs, session_id, session, history, []


async def _persist_messages(uid: str, session_id: str, session: dict, message: str, reply_text: str,
                            result_meta: dict, rag_docs: list[dict]) -> tuple[dict, dict, dict]:
    sessions_key = k_ai_sessions(uid)
    msg_key = k_ai_messages(uid, session_id)
    ts = now_iso()
    user_msg = {"role": "user", "content": message, "createdAt": ts}
    assistant_msg = {
        "role": "assistant", "content": reply_text, "createdAt": ts,
        "mode": result_meta.get("mode", "local"),
        "provider": result_meta.get("provider", "内置教研知识引擎"),
        "suggestions": result_meta.get("suggestions", []),
        "sources": result_meta.get("sources", []),
        "rag": bool(rag_docs),
        "aiGenerated": True,
    }
    await store.r.rpush(msg_key, json.dumps(user_msg, ensure_ascii=False), json.dumps(assistant_msg, ensure_ascii=False))
    session["updatedAt"] = ts
    session["preview"] = reply_text.replace("\n", " ")[:80]
    await store.hset_json(sessions_key, session_id, session)
    return user_msg, assistant_msg, session


@app.post("/internal/ai/chat")
async def ai_chat(body: InternalChatIn) -> dict:
    message, ctx, rag_docs, session_id, session, history, _ = await _prepare_chat(body)
    uid = body.userId
    result = await ai_engine.tutor_answer(message, ctx, history, provider=body.provider or "auto", rag_docs=rag_docs)
    reply_text, guard_blocked = ai_guard.guard_model_output(result["reply"])
    user_msg, assistant_msg, session2 = await _persist_messages(uid, session_id, session, message, reply_text, result, rag_docs)
    return {
        "sessionId": session_id, "session": session2, "reply": reply_text,
        "suggestions": result.get("suggestions", []), "mode": result.get("mode", "local"),
        "provider": result.get("provider", "内置教研知识引擎"),
        "sources": result.get("sources", []), "messages": [user_msg, assistant_msg],
        "aiGenerated": True, "aiGuardBlocked": guard_blocked,
        "notice": ai_guard.AI_GENERATED_NOTICE, "promptVersion": ai_engine.PROMPT_VERSION,
    }


@app.post("/internal/ai/chat/stream")
async def ai_chat_stream(body: InternalChatIn):
    message, ctx, rag_docs, session_id, session, history, _ = await _prepare_chat(body)
    uid = body.userId

    async def event_gen():
        local_reply, suggestions = ai_engine.generate_local_reply(message, ctx)
        rag_sources = ai_engine.format_sources(rag_docs)
        full_text = ""
        meta = {"sessionId": session_id, "mode": "local", "provider": "内置教研知识引擎",
                "suggestions": suggestions, "sources": rag_sources,
                "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE}
        if ai_engine.local_reply_ready(local_reply):
            started = time.perf_counter()
            full_text, _ = ai_guard.guard_model_output(local_reply)
            ai_observability.record_call(
                provider="内置教研知识引擎", mode="local", stream=True, ok=True,
                latency_ms=(time.perf_counter() - started) * 1000,
                prompt_text=message, completion_text=full_text,
                prompt_version=ai_engine.PROMPT_VERSION,
            )
            yield _sse("meta", meta)
            for piece in _chunk_text(full_text):
                yield _sse("delta", {"text": piece})
                await asyncio.sleep(0)
        else:
            streamed = False
            stream_attempted = False
            partial = False
            if settings.llm_api_key:
                stream_attempted = True
                meta.update(mode="custom-llm", provider=f"自定义大模型（{settings.llm_model}）")
                yield _sse("meta", meta)
                buf: list[str] = []
                messages = ai_engine._build_messages(message, ctx, history, rag_docs)
                prompt_text = ai_engine.messages_text(messages)
                started = time.perf_counter()
                stream_error = ""
                try:
                    async for delta in ai_engine.llm_stream(messages, timeout=60.0):
                        partial = True
                        buf.append(delta)
                        yield _sse("delta", {"text": delta})
                    candidate = "".join(buf).strip()
                    if ai_engine._valid_reply(candidate):
                        guarded, flagged = ai_guard.guard_model_output(candidate)
                        if flagged:
                            yield _sse("reset", {"reason": "content_guard"})
                            full_text = guarded
                            meta["aiGuardBlocked"] = True
                            yield _sse("meta", meta)
                        else:
                            full_text = candidate
                        streamed = True
                    else:
                        stream_error = "empty or invalid reply"
                        streamed = False
                except Exception as exc:  # noqa: BLE001
                    stream_error = str(exc)[:120] or "stream interrupted"
                    streamed = False
                ai_observability.record_call(
                    provider=f"自定义大模型（{settings.llm_model}）", mode="custom-llm",
                    model=settings.llm_model, stream=True, ok=streamed,
                    latency_ms=(time.perf_counter() - started) * 1000,
                    prompt_text=prompt_text, completion_text="".join(buf),
                    error=stream_error, prompt_version=ai_engine.PROMPT_VERSION,
                )
            if not streamed:
                if stream_attempted:
                    fb_reply, fb_suggestions = ai_engine.generate_local_reply(message, ctx)
                    if not ai_engine.local_reply_ready(fb_reply):
                        fb_reply = "AI 服务暂时不稳定，请稍后重试；你也可以先查看错题本和视频精讲。"
                    fb_reply, _ = ai_guard.guard_model_output(fb_reply)
                    meta = {
                        "sessionId": session_id, "mode": "local", "provider": "内置教研知识引擎",
                        "suggestions": fb_suggestions, "sources": rag_sources,
                        "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE,
                    }
                    if partial:
                        yield _sse("reset", {"reason": "stream_interrupted"})
                    yield _sse("meta", meta)
                    full_text = fb_reply
                    started = time.perf_counter()
                    ai_observability.record_call(
                        provider="内置教研知识引擎", mode="local", stream=True, ok=True,
                        fallback=True, latency_ms=(time.perf_counter() - started) * 1000,
                        prompt_text=message, completion_text=full_text,
                        prompt_version=ai_engine.PROMPT_VERSION,
                    )
                    for piece in _chunk_text(full_text):
                        yield _sse("delta", {"text": piece})
                        await asyncio.sleep(0)
                else:
                    result = await ai_engine.tutor_answer(message, ctx, history, provider=body.provider or "auto", rag_docs=rag_docs)
                    full_text, _ = ai_guard.guard_model_output(result["reply"])
                    meta = {"sessionId": session_id, "mode": result.get("mode", "local"),
                            "provider": result.get("provider", "内置教研知识引擎"),
                            "suggestions": result.get("suggestions", []), "sources": result.get("sources", rag_sources),
                            "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE}
                    yield _sse("meta", meta)
                    for piece in _chunk_text(full_text):
                        yield _sse("delta", {"text": piece})
                        await asyncio.sleep(0)
        user_msg, assistant_msg, session2 = await _persist_messages(uid, session_id, session, message, full_text, meta, rag_docs)
        done = {
            "sessionId": session_id, "session": session2, "reply": full_text,
            "suggestions": meta.get("suggestions", []), "mode": meta.get("mode", "local"),
            "provider": meta.get("provider", "内置教研知识引擎"), "sources": meta.get("sources", []),
            "messages": [user_msg, assistant_msg],
            "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE,
            "promptVersion": ai_engine.PROMPT_VERSION,
        }
        yield _sse("done", done)

    return StreamingResponse(
        event_gen(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ================================================================== sessions

@app.get("/internal/ai/sessions")
async def ai_sessions(userId: str = Query(min_length=1)) -> dict:
    raw = await store.hgetall_json(k_ai_sessions(userId))
    items = []
    for sid, s in raw.items():
        item = dict(s)
        item["messageCount"] = await store.r.llen(k_ai_messages(userId, sid))
        items.append(item)
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return {"items": items, "total": len(items)}


@app.get("/internal/ai/sessions/{session_id}")
async def ai_session_detail(session_id: str, userId: str = Query(min_length=1)) -> dict:
    session = await store.hget_json(k_ai_sessions(userId), session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    messages = await store.lrange_json(k_ai_messages(userId, session_id))
    return {"session": session, "messages": messages}


@app.delete("/internal/ai/sessions/{session_id}")
async def ai_session_delete(session_id: str, userId: str = Query(min_length=1)) -> dict:
    await store.r.hdel(k_ai_sessions(userId), session_id)
    await store.delete(k_ai_messages(userId, session_id))
    return {"deleted": True, "sessionId": session_id}
