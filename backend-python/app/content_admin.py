# -*- coding: utf-8 -*-
"""内容管理覆盖层：管理员对院校/分数线、题库、视频的修改以「补丁」形式叠加在 Java 只读目录之上。

- 读取：内存 TTL 缓存 + Redis Hash（`content:override:{kind}`）+ MySQL `content_overrides` 持久化
- 写入：同步更新 Redis 与 MySQL（MySQL 失败进入补偿队列），并清理目录缓存与 RAG 索引
- 支持软删除（deleted=True）与字段级白名单校验
"""
from __future__ import annotations

import copy
import json
import time
from typing import Any

from . import db, persistence
from .config import settings
from .store import store
from .utils import now_iso

KINDS = ("school", "question", "video")

ALLOWED_FIELDS: dict[str, set[str]] = {
    "school": {
        "name", "province", "city", "level", "tier", "program", "college", "score2026",
        "scoreLines", "singleLine2026", "enrollCount", "ratio", "tags", "description",
        "features", "website", "isFeatured", "exam", "code",
    },
    "question": {
        "stem", "options", "answer", "explanation", "difficulty", "knowledgePoints",
        "module", "section", "score", "videoId", "type", "acceptedAnswers", "scorePoints",
    },
    "video": {
        "title", "instructor", "instructorTag", "difficulty", "durationMin", "durationLabel",
        "summary", "description", "tags", "highlights", "rating", "learners",
    },
}

_CACHE: dict[str, Any] = {"loaded_at": 0.0, "data": {}}
_TTL_SECONDS = 10.0


def _key(kind: str) -> str:
    return f"content:override:{kind}"


def invalidate_cache() -> None:
    _CACHE["loaded_at"] = 0.0
    _CACHE["data"] = {}


def invalidate_downstream() -> None:
    """清理目录客户端缓存与 RAG 索引，让管理员的修改立即生效。"""
    invalidate_cache()
    try:
        from .catalog import catalog

        catalog.invalidate()
    except Exception:
        pass
    try:
        from . import rag

        rag.invalidate()
    except Exception:
        pass


async def _load_kind(kind: str, force: bool = False) -> dict[str, dict]:
    if not force and time.time() - _CACHE["loaded_at"] < _TTL_SECONDS and kind in _CACHE["data"]:
        return _CACHE["data"][kind]
    data = await store.hgetall_json(_key(kind))
    if not data and db.mysql_status().get("connected"):
        rows = await db.override_list(kind)
        if rows:
            pipe = store.r.pipeline()
            for row in rows:
                data[row["targetId"]] = row
                pipe.hset(_key(kind), row["targetId"], __import__("json").dumps(row, ensure_ascii=False))
            await pipe.execute()
    _CACHE["data"][kind] = data
    _CACHE["loaded_at"] = time.time()
    return data


async def get_override(kind: str, target_id: str) -> dict | None:
    data = await _load_kind(kind)
    return data.get(target_id)


async def list_overrides(kind: str | None = None) -> list[dict]:
    kinds = [kind] if kind in KINDS else list(KINDS)
    out: list[dict] = []
    for k in kinds:
        data = await _load_kind(k)
        for row in data.values():
            out.append({
                "kind": row.get("kind", k), "targetId": row.get("targetId", ""),
                "patch": row.get("patch") or {}, "deleted": bool(row.get("deleted")),
                "updatedBy": row.get("updatedBy", ""), "updatedAt": row.get("updatedAt", ""),
            })
    out.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return out


DIFFICULTIES = {"基础", "中等", "较难", "困难"}
QUESTION_TYPES = {"single", "multi", "fill", "essay"}


def _check_str(field: str, value: Any, max_len: int, *, allow_empty: bool = True) -> str:
    if not isinstance(value, str):
        raise ValueError(f"字段 {field} 必须为字符串")
    if len(value) > max_len:
        raise ValueError(f"字段 {field} 长度不能超过 {max_len}")
    if not allow_empty and not value.strip():
        raise ValueError(f"字段 {field} 不能为空")
    return value


def _check_int(field: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"字段 {field} 必须为整数")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"字段 {field} 必须为整数")
    iv = int(value)
    if iv < lo or iv > hi:
        raise ValueError(f"字段 {field} 需在 {lo}—{hi} 之间")
    return iv


def _check_num(field: str, value: Any, lo: float, hi: float) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"字段 {field} 必须为数字")
    if value < lo or value > hi:
        raise ValueError(f"字段 {field} 需在 {lo}—{hi} 之间")
    return value


def _check_str_list(field: str, value: Any, max_items: int, max_len: int) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"字段 {field} 必须为字符串数组")
    if len(value) > max_items:
        raise ValueError(f"字段 {field} 最多 {max_items} 项")
    out: list[str] = []
    for it in value:
        if not isinstance(it, str):
            raise ValueError(f"字段 {field} 的每一项都必须为字符串")
        if len(it) > max_len:
            raise ValueError(f"字段 {field} 单项长度不能超过 {max_len}")
        out.append(it)
    return out


def _validate_school(patch: dict) -> dict:
    out: dict[str, Any] = {}
    for k, v in patch.items():
        if k == "name":
            out[k] = _check_str(k, v, 60, allow_empty=False)
        elif k in ("province", "city", "level", "exam", "code"):
            out[k] = _check_str(k, v, 40)
        elif k in ("program", "college", "tier"):
            out[k] = _check_str(k, v, 80)
        elif k == "description":
            out[k] = _check_str(k, v, 2000)
        elif k == "website":
            out[k] = _check_str(k, v, 300)
        elif k == "score2026":
            out[k] = _check_int(k, v, 0, 500)
        elif k == "enrollCount":
            out[k] = _check_int(k, v, 0, 5000)
        elif k == "isFeatured":
            if not isinstance(v, bool):
                raise ValueError("字段 isFeatured 必须为布尔值")
            out[k] = v
        elif k == "tags":
            out[k] = _check_str_list(k, v, 12, 40)
        elif k == "features":
            out[k] = _check_str_list(k, v, 20, 200)
        elif k == "ratio":
            if isinstance(v, str):
                out[k] = _check_str(k, v, 20)
            else:
                out[k] = _check_num(k, v, 0, 100)
        elif k == "scoreLines":
            if not isinstance(v, list) or len(v) > 12:
                raise ValueError("字段 scoreLines 必须为不超过 12 项的数组")
            rows = []
            for it in v:
                if not isinstance(it, dict):
                    raise ValueError("字段 scoreLines 的每一项必须为对象")
                rows.append({
                    "year": _check_int("scoreLines.year", it.get("year"), 2000, 2100),
                    "score": _check_num("scoreLines.score", it.get("score"), 0, 500),
                })
            out[k] = rows
        elif k == "singleLine2026":
            if not isinstance(v, dict):
                raise ValueError("字段 singleLine2026 必须为对象")
            if len(v) > 12:
                raise ValueError("字段 singleLine2026 最多 12 项")
            clean: dict[str, int] = {}
            for sk, sv in v.items():
                if not isinstance(sk, str) or len(sk) > 20:
                    raise ValueError("字段 singleLine2026 的键名不合法")
                clean[sk] = _check_int(f"singleLine2026.{sk}", sv, 0, 300)
            out[k] = clean
        else:
            raise ValueError(f"不允许修改的字段: {k}")
    return out


def _validate_question(patch: dict) -> dict:
    out: dict[str, Any] = {}
    for k, v in patch.items():
        if k == "stem":
            out[k] = _check_str(k, v, 6000)
        elif k in ("module", "section"):
            out[k] = _check_str(k, v, 80)
        elif k == "videoId":
            out[k] = _check_str(k, v, 100)
        elif k == "difficulty":
            s = _check_str(k, v, 10)
            if s not in DIFFICULTIES:
                raise ValueError("字段 difficulty 仅支持 基础 / 中等 / 较难 / 困难")
            out[k] = s
        elif k == "type":
            s = _check_str(k, v, 16)
            if s not in QUESTION_TYPES:
                raise ValueError("字段 type 仅支持 single / multi / fill / essay")
            out[k] = s
        elif k == "score":
            out[k] = _check_num(k, v, 0, 100)
        elif k == "answer":
            if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                raise ValueError("字段 answer 必须为字符串或数字")
            if isinstance(v, str) and len(v) > 2000:
                raise ValueError("字段 answer 长度不能超过 2000")
            out[k] = v
        elif k in ("acceptedAnswers",):
            out[k] = _check_str_list(k, v, 10, 500)
        elif k in ("scorePoints",):
            out[k] = _check_str_list(k, v, 20, 200)
        elif k == "knowledgePoints":
            out[k] = _check_str_list(k, v, 20, 40)
        elif k == "options":
            if not isinstance(v, list) or len(v) > 12:
                raise ValueError("字段 options 必须为不超过 12 项的数组")
            opts = []
            for it in v:
                if not isinstance(it, dict):
                    raise ValueError("字段 options 的每一项必须为对象")
                opts.append({
                    "key": _check_str("options.key", it.get("key"), 8, allow_empty=False),
                    "text": _check_str("options.text", it.get("text"), 2000),
                })
            out[k] = opts
        elif k == "explanation":
            if not isinstance(v, dict):
                raise ValueError("字段 explanation 必须为对象")
            exp: dict[str, str] = {}
            for ek, ev in v.items():
                if not isinstance(ek, str) or len(ek) > 40:
                    raise ValueError("字段 explanation 的键名不合法")
                exp[ek] = _check_str(f"explanation.{ek}", ev, 4000)
            if len(json.dumps(exp, ensure_ascii=False)) > 16000:
                raise ValueError("字段 explanation 总大小不能超过 16000 字符")
            out[k] = exp
        else:
            raise ValueError(f"不允许修改的字段: {k}")
    return out


def _validate_video(patch: dict) -> dict:
    out: dict[str, Any] = {}
    for k, v in patch.items():
        if k == "title":
            out[k] = _check_str(k, v, 120, allow_empty=False)
        elif k in ("instructor", "instructorTag", "durationLabel"):
            out[k] = _check_str(k, v, 40)
        elif k == "difficulty":
            s = _check_str(k, v, 10)
            if s not in DIFFICULTIES:
                raise ValueError("字段 difficulty 仅支持 基础 / 中等 / 较难 / 困难")
            out[k] = s
        elif k == "durationMin":
            out[k] = _check_int(k, v, 0, 600)
        elif k == "learners":
            out[k] = _check_int(k, v, 0, 10_000_000)
        elif k == "rating":
            out[k] = _check_num(k, v, 0, 10)
        elif k == "summary":
            out[k] = _check_str(k, v, 2000)
        elif k == "description":
            out[k] = _check_str(k, v, 8000)
        elif k == "tags":
            out[k] = _check_str_list(k, v, 12, 40)
        elif k == "highlights":
            out[k] = _check_str_list(k, v, 20, 200)
        else:
            raise ValueError(f"不允许修改的字段: {k}")
    return out


_VALIDATORS = {
    "school": _validate_school,
    "question": _validate_question,
    "video": _validate_video,
}


def validate_patch(kind: str, patch: dict, *, allow_empty: bool = False) -> dict:
    if kind not in ALLOWED_FIELDS:
        raise ValueError("不支持的内容类型")
    if not isinstance(patch, dict):
        raise ValueError("patch 必须为对象")
    if not patch and not allow_empty:
        raise ValueError("patch 不能为空")
    allowed = ALLOWED_FIELDS[kind]
    unknown = [k for k in patch if k not in allowed]
    if unknown:
        raise ValueError(f"不允许修改的字段: {', '.join(unknown)}")
    # 字段名白名单之后继续做类型与大小校验，防止把分数写成字符串、塞入超大内容
    return _VALIDATORS[kind](patch)


async def save_override(kind: str, target_id: str, patch: dict, *, deleted: bool = False, actor: dict | None = None) -> dict:
    patch = validate_patch(kind, patch or {}, allow_empty=deleted)
    ts = now_iso()
    record = {
        "kind": kind, "targetId": target_id, "patch": patch, "deleted": bool(deleted),
        "updatedBy": (actor or {}).get("id", ""), "updatedAt": ts,
    }
    await store.hset_json(_key(kind), target_id, record)
    await persistence.persist_override(kind, target_id, patch, bool(deleted), record["updatedBy"], ts)
    invalidate_downstream()
    return record


async def reset_override(kind: str, target_id: str) -> None:
    await store.r.hdel(_key(kind), target_id)
    await persistence.delete_override(kind, target_id)
    invalidate_downstream()


# ------------------------------------------------------------------ apply helpers

def _merge(base: dict, record: dict) -> dict | None:
    if not record:
        return base
    if record.get("deleted"):
        return None
    merged = copy.deepcopy(base)
    merged.update(copy.deepcopy(record.get("patch") or {}))
    merged["hasOverride"] = True
    merged["overrideUpdatedAt"] = record.get("updatedAt", "")
    return merged


async def apply_school(school: dict) -> dict | None:
    if not school:
        return school
    rec = await get_override("school", school.get("id", ""))
    return _merge(school, rec)


async def apply_school_list(data: dict) -> dict:
    if not isinstance(data, dict) or not data.get("items"):
        return data
    out = []
    for item in data["items"]:
        rec = await get_override("school", item.get("id", ""))
        merged = _merge(item, rec)
        if merged is not None:
            out.append(merged)
    data["items"] = out
    data["total"] = len(out)
    return data


async def apply_paper(paper: dict) -> dict | None:
    if not paper:
        return paper
    questions = paper.get("questions")
    if not isinstance(questions, list):
        return paper
    data = await _load_kind("question")
    if not data:
        return paper
    pid = paper.get("id", "")
    prefix = f"{pid}:"
    new_questions = []
    changed = False
    for q in questions:
        qid = q.get("id", "")
        rec = data.get(prefix + qid) or data.get(qid)
        if not rec:
            new_questions.append(q)
            continue
        merged = _merge(q, rec)
        changed = True
        if merged is not None:
            new_questions.append(merged)
    if not changed:
        return paper
    out = copy.deepcopy(paper)
    out["questions"] = new_questions
    out["questionCount"] = len(new_questions)
    out["hasOverride"] = True
    return out


async def apply_paper_list(data: dict) -> dict:
    if not isinstance(data, dict) or not data.get("items"):
        return data
    data["items"] = [await apply_paper(p) for p in data["items"]]
    return data


async def apply_video(video: dict) -> dict | None:
    if not video:
        return video
    rec = await get_override("video", video.get("id", ""))
    return _merge(video, rec)


async def apply_video_list(items: list[dict]) -> list[dict]:
    if not items:
        return items
    out = []
    for v in items:
        rec = await get_override("video", v.get("id", ""))
        merged = _merge(v, rec)
        if merged is not None:
            out.append(merged)
    return out


# ------------------------------------------------------------------ audit

async def record_audit(actor: dict, action: str, target_kind: str, target_id: str, detail: dict | None = None) -> dict:
    entry = {
        "actorId": actor.get("id", ""), "actorName": actor.get("name", ""),
        "action": action, "targetKind": target_kind, "targetId": target_id,
        "detail": detail or {}, "createdAt": now_iso(),
    }
    try:
        await store.r.lpush("admin:audit", __import__("json").dumps(entry, ensure_ascii=False))
        await store.r.ltrim("admin:audit", 0, 499)
    except Exception:
        pass
    await persistence.persist_audit(entry)
    return entry


async def list_audit(limit: int = 100) -> list[dict]:
    limit = max(1, min(limit, 300))
    rows: list[dict] = []
    if db.mysql_status().get("connected"):
        rows = await db.audit_list(limit)
    if not rows:
        raw = await store.lrange_json("admin:audit", 0, limit - 1)
        rows = raw
    return rows[:limit]


async def audit_count() -> int:
    try:
        return int(await store.r.llen("admin:audit"))
    except Exception:
        return 0
