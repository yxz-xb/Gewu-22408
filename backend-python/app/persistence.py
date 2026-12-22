# -*- coding: utf-8 -*-
"""MySQL 持久化编排：写穿 + Redis 补偿队列（outbox）+ 读穿回源。

写路径：先写 Redis（在线数据），再同步 MySQL；MySQL 不可用时把操作写入 Redis 队列
`sync:outbox`，后台任务在 MySQL 恢复后按 FIFO 重放，失败超过上限进入死信队列 `sync:dead`。
读路径：优先 Redis；Redis 缺失（例如缓存被清空）时从 MySQL 回源并回填缓存。
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from . import db, metrics
from .config import settings
from .store import store
from .utils import now_iso

logger = logging.getLogger("yantu.sync")


def k_notes(uid: str) -> str:
    return f"u:{uid}:notes"


def k_vocab(uid: str) -> str:
    return f"u:{uid}:vocab"


def k_attempts(uid: str) -> str:
    return f"u:{uid}:attempts"


def k_attempt(aid: str) -> str:
    return f"attempt:{aid}"


def k_wrongs(uid: str) -> str:
    return f"u:{uid}:wrongs"

OUTBOX_KEY = "sync:outbox"
DEAD_KEY = "sync:dead"
STATS_KEY = "sync:stats"

_FLUSH_LOCK = asyncio.Lock()
_STATS: dict[str, Any] = {"lastFlushAt": "", "lastError": "", "flushedTotal": 0, "failedTotal": 0, "deadTotal": 0}


def _mysql_on() -> bool:
    return bool(settings.mysql_enabled)


async def _enqueue(op: str, payload: dict) -> None:
    item = {"op": op, "payload": payload, "createdAt": now_iso(), "retries": 0}
    # 队列长度上限：MySQL 长时间故障时合并旧快照，避免 Redis 被整份笔记/用户 JSON 打满
    max_size = max(100, settings.outbox_max_size)
    size = await outbox_size()
    if size >= max_size:
        overflow = size - max_size + 1
        try:
            # 丢弃最旧的溢出项（左出队），保留最近操作
            for _ in range(overflow):
                await store.r.lpop(OUTBOX_KEY)
            metrics.inc("outbox_overflow_total")
            logger.warning("outbox 超过上限 %s，丢弃 %s 条最旧操作", max_size, overflow)
        except Exception:
            pass
    await store.r.rpush(OUTBOX_KEY, json.dumps(item, ensure_ascii=False))
    metrics.inc("outbox_enqueued_total")


# ------------------------------------------------------------------ write-through helpers

async def persist_user(user: dict) -> bool:
    if not _mysql_on():
        return True
    ok = await db.user_save(user)
    if not ok:
        await _enqueue("user_save", {"user": user})
    return ok


async def persist_user_role(uid: str, role: str) -> bool:
    if not _mysql_on():
        return True
    ok = bool(await db.user_set_role(uid, role))
    if not ok:
        await _enqueue("user_role", {"uid": uid, "role": role})
    return ok


async def persist_wrong(uid: str, paper: dict, item: dict, is_correct: bool, when: str) -> bool:
    if not _mysql_on():
        return True
    ok = await db.wrong_upsert(uid, paper, item, is_correct, when)
    if not ok:
        await _enqueue("wrong_upsert", {"uid": uid, "paper": paper, "item": item, "is_correct": is_correct, "when": when})
    return ok


async def patch_wrong(uid: str, qid: str, *, mastered: bool | None = None, note: str | None = None) -> dict | None:
    if not _mysql_on():
        return None
    updated = await db.wrong_patch(uid, qid, mastered=mastered, note=note)
    if updated is None:
        await _enqueue("wrong_patch", {"uid": uid, "qid": qid, "mastered": mastered, "note": note})
    return updated


async def delete_wrong(uid: str, qid: str) -> bool:
    if not _mysql_on():
        return False
    ok = await db.wrong_delete(uid, qid)
    if not ok:
        await _enqueue("wrong_delete", {"uid": uid, "qid": qid})
    return ok


async def persist_note(uid: str, note: dict) -> bool:
    if not _mysql_on():
        return True
    ok = await db.note_upsert(uid, note)
    if not ok:
        await _enqueue("note_upsert", {"uid": uid, "note": note})
    return ok


async def delete_note(uid: str, note_id: str) -> bool:
    if not _mysql_on():
        return True
    ok = await db.note_delete(uid, note_id)
    if not ok:
        await _enqueue("note_delete", {"uid": uid, "note_id": note_id})
    return ok


async def persist_vocab(uid: str, item: dict) -> bool:
    if not _mysql_on():
        return True
    ok = await db.vocab_upsert(uid, item)
    if not ok:
        await _enqueue("vocab_upsert", {"uid": uid, "item": item})
    return ok


async def delete_vocab(uid: str, word: str) -> bool:
    if not _mysql_on():
        return True
    ok = await db.vocab_delete(uid, word)
    if not ok:
        await _enqueue("vocab_delete", {"uid": uid, "word": word})
    return ok


async def persist_attempt(attempt: dict) -> bool:
    if not _mysql_on():
        return True
    ok = await db.attempt_upsert(attempt)
    if not ok:
        await _enqueue("attempt_upsert", {"attempt": attempt})
    return ok


async def persist_override(kind: str, target_id: str, patch: dict | None, deleted: bool, updated_by: str, updated_at: str) -> bool:
    if not _mysql_on():
        return True
    ok = await db.override_upsert(kind, target_id, patch, deleted, updated_by, updated_at)
    if not ok:
        await _enqueue("override_upsert", {
            "kind": kind, "target_id": target_id, "patch": patch, "deleted": deleted,
            "updated_by": updated_by, "updated_at": updated_at,
        })
    return ok


async def delete_override(kind: str, target_id: str) -> bool:
    if not _mysql_on():
        return True
    ok = await db.override_delete(kind, target_id)
    if not ok:
        await _enqueue("override_delete", {"kind": kind, "target_id": target_id})
    return ok


async def persist_audit(entry: dict) -> bool:
    if not _mysql_on():
        return True
    ok = await db.audit_add(entry)
    if not ok:
        await _enqueue("audit_add", {"entry": entry})
    return ok


# ------------------------------------------------------------------ read-through hydration

async def hydrate_notes(uid: str) -> None:
    """Redis 中笔记为空且尚未回源过时，从 MySQL 回填。"""
    if not _mysql_on():
        return
    marker = f"u:{uid}:notes:hydrated"
    if await store.r.get(marker) or await store.r.hlen(k_notes(uid)):
        return
    rows = await db.notes_list(uid)
    if rows:
        key = k_notes(uid)
        pipe = store.r.pipeline()
        for n in rows:
            pipe.hset(key, n["id"], json.dumps(n, ensure_ascii=False))
        await pipe.execute()
    await store.r.set(marker, "1", ex=1800)


async def hydrate_vocab(uid: str) -> None:
    if not _mysql_on():
        return
    marker = f"u:{uid}:vocab:hydrated"
    if await store.r.get(marker) or await store.r.hlen(k_vocab(uid)):
        return
    rows = await db.vocab_list(uid)
    if rows:
        key = k_vocab(uid)
        pipe = store.r.pipeline()
        for item in rows:
            pipe.hset(key, item.get("word", ""), json.dumps(item, ensure_ascii=False))
        await pipe.execute()
    await store.r.set(marker, "1", ex=1800)


async def hydrate_wrongs(uid: str) -> None:
    """Redis 错题缓存为空且尚未回源过时，从 MySQL 回填。"""
    if not _mysql_on():
        return
    marker = f"u:{uid}:wrongs:hydrated"
    if await store.r.get(marker) or await store.r.hlen(k_wrongs(uid)):
        return
    rows = await db.wrong_list(uid)
    if rows:
        key = k_wrongs(uid)
        pipe = store.r.pipeline()
        for row in rows:
            qid = row.get("questionId", "")
            if qid:
                pipe.hset(key, qid, json.dumps(row, ensure_ascii=False))
        await pipe.execute()
    await store.r.set(marker, "1", ex=1800)


async def hydrate_attempts(uid: str, limit: int = 100) -> None:
    if not _mysql_on():
        return
    marker = f"u:{uid}:attempts:hydrated"
    if await store.r.get(marker) or await store.r.llen(k_attempts(uid)):
        return
    rows = await db.attempt_list(uid, limit)
    if rows:
        for att in rows:
            await store.set_json(k_attempt(att["id"]), att)
            await store.r.rpush(k_attempts(uid), att["id"])
    await store.r.set(marker, "1", ex=1800)


# ------------------------------------------------------------------ outbox replay

async def _is_stale(op: str, payload: dict) -> bool:
    """乱序保护：MySQL 故障期间用户已在 Redis 更新到更新版本时，跳过旧快照的重放，避免覆盖回旧数据。"""
    try:
        if op == "note_upsert":
            uid, note = payload.get("uid", ""), payload.get("note") or {}
            current = await store.get_json(k_notes(uid) + ":" + note.get("id", ""))
            if not current:
                # 直接用 hash 取
                raw = await store.r.hget(k_notes(uid), note.get("id", ""))
                if raw:
                    current = json.loads(raw)
            if current and current.get("updatedAt") and note.get("updatedAt"):
                return str(current["updatedAt"]) > str(note["updatedAt"])
        elif op == "vocab_upsert":
            uid, item = payload.get("uid", ""), payload.get("item") or {}
            raw = await store.r.hget(k_vocab(uid), item.get("word", ""))
            if raw:
                current = json.loads(raw)
                if current.get("addedAt") and item.get("addedAt"):
                    return str(current["addedAt"]) > str(item["addedAt"])
        elif op == "user_save":
            user = payload.get("user") or {}
            current = await store.get_json(f"user:{user.get('id', '')}")
            if current and current.get("updatedAt") and user.get("updatedAt"):
                return str(current["updatedAt"]) > str(user["updatedAt"])
    except Exception:
        # 读取失败时保守重放，不阻塞补偿
        return False
    return False


async def _execute(op: str, payload: dict) -> bool:
    if op == "user_save":
        return bool(await db.user_save(payload.get("user") or {}))
    if op == "user_role":
        return bool(await db.user_set_role(payload.get("uid", ""), payload.get("role", "user")))
    if op == "wrong_upsert":
        return bool(await db.wrong_upsert(
            payload.get("uid", ""), payload.get("paper") or {}, payload.get("item") or {},
            bool(payload.get("is_correct")), payload.get("when", ""),
        ))
    if op == "wrong_patch":
        return bool(await db.wrong_patch(
            payload.get("uid", ""), payload.get("qid", ""),
            mastered=payload.get("mastered"), note=payload.get("note"),
        ))
    if op == "wrong_delete":
        return bool(await db.wrong_delete(payload.get("uid", ""), payload.get("qid", "")))
    if op == "note_upsert":
        return bool(await db.note_upsert(payload.get("uid", ""), payload.get("note") or {}))
    if op == "note_delete":
        return bool(await db.note_delete(payload.get("uid", ""), payload.get("note_id", "")))
    if op == "vocab_upsert":
        return bool(await db.vocab_upsert(payload.get("uid", ""), payload.get("item") or {}))
    if op == "vocab_delete":
        return bool(await db.vocab_delete(payload.get("uid", ""), payload.get("word", "")))
    if op == "attempt_upsert":
        return bool(await db.attempt_upsert(payload.get("attempt") or {}))
    if op == "override_upsert":
        return bool(await db.override_upsert(
            payload.get("kind", ""), payload.get("target_id", ""), payload.get("patch") or {},
            bool(payload.get("deleted")), payload.get("updated_by", ""), payload.get("updated_at", ""),
        ))
    if op == "override_delete":
        return bool(await db.override_delete(payload.get("kind", ""), payload.get("target_id", "")))
    if op == "audit_add":
        return bool(await db.audit_add(payload.get("entry") or {}))
    logger.warning("unknown outbox op: %s", op)
    return False


async def outbox_size() -> int:
    try:
        return int(await store.r.llen(OUTBOX_KEY))
    except Exception:
        return 0


async def outbox_stats() -> dict:
    pending = await outbox_size()
    try:
        dead = int(await store.r.llen(DEAD_KEY))
    except Exception:
        dead = 0
    return {
        "pending": pending,
        "dead": dead,
        "flushedTotal": _STATS["flushedTotal"],
        "failedTotal": _STATS["failedTotal"],
        "deadTotal": _STATS["deadTotal"],
        "lastFlushAt": _STATS["lastFlushAt"],
        "lastError": _STATS["lastError"],
    }


async def flush_outbox(limit: int = 50) -> dict:
    """重放补偿队列；返回本轮处理结果。仅当 MySQL 可用时执行。"""
    async with _FLUSH_LOCK:
        result = {"flushed": 0, "failed": 0, "dead": 0, "pending": 0}
        if not _mysql_on():
            result["pending"] = await outbox_size()
            return result
        pending = await outbox_size()
        if pending == 0:
            result["pending"] = 0
            return result
        if not db.mysql_status().get("connected"):
            ok = await asyncio.to_thread(db.ensure_schema_sync)
            if not ok:
                result["pending"] = pending
                _STATS["lastError"] = "mysql unavailable"
                return result
        max_retries = max(1, settings.outbox_max_retries)
        batch = min(max(1, limit), pending)
        for _ in range(batch):
            raw = await store.r.lpop(OUTBOX_KEY)
            if raw is None:
                break
            try:
                item = json.loads(raw)
            except Exception:
                result["failed"] += 1
                continue
            op, payload = item.get("op", ""), item.get("payload") or {}
            # 乱序保护：Redis 已更新到更新版本时，跳过这条旧快照
            if await _is_stale(op, payload):
                metrics.inc("outbox_stale_skipped_total")
                result["flushed"] += 1
                continue
            ok = await _execute(op, payload)
            if ok:
                result["flushed"] += 1
                _STATS["flushedTotal"] += 1
                metrics.inc("outbox_flushed_total")
            else:
                retries = int(item.get("retries") or 0) + 1
                item["retries"] = retries
                if retries >= max_retries:
                    await store.r.rpush(DEAD_KEY, json.dumps(item, ensure_ascii=False))
                    result["dead"] += 1
                    _STATS["deadTotal"] += 1
                    metrics.inc("outbox_dead_total")
                else:
                    await store.r.rpush(OUTBOX_KEY, json.dumps(item, ensure_ascii=False))
                    result["failed"] += 1
                    _STATS["failedTotal"] += 1
                    metrics.inc("outbox_retry_total")
        result["pending"] = await outbox_size()
        _STATS["lastFlushAt"] = now_iso()
        _STATS["lastError"] = "" if result["failed"] == 0 and result["dead"] == 0 else "some operations failed"
        return result


async def sync_loop(interval: float | None = None) -> None:
    """后台补偿任务：周期性重放 outbox；MySQL 恢复后自动追平。"""
    wait = interval if interval is not None else settings.sync_interval_seconds
    while True:
        try:
            await asyncio.sleep(max(1.0, wait))
            if _mysql_on() and await outbox_size() > 0:
                res = await flush_outbox()
                if res["flushed"] or res["dead"]:
                    logger.info("outbox flushed=%s failed=%s dead=%s pending=%s", res["flushed"], res["failed"], res["dead"], res["pending"])
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("sync loop error: %s", exc)
