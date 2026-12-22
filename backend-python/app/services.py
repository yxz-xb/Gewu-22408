# -*- coding: utf-8 -*-
"""学习数据聚合、做题判分编排、笔记 / 生词本 / 计划等业务逻辑。"""
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from fastapi import HTTPException

from . import db
from . import persistence
from . import practice as pg
from .catalog import catalog
from .config import settings
from .knowledge import SUB_SHORT, SUBJECT_NAMES
from .store import store
from .utils import clamp, date_str, dt_iso, new_id, now, now_iso, today_str

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
SUBJECT_ORDER = ["politics", "english", "math", "408"]


def settings_mysql_enabled() -> bool:
    return bool(settings.mysql_enabled)


# ------------------------------------------------------------------ keys

def k_attempts(uid: str) -> str:
    return f"u:{uid}:attempts"


def k_attempt(aid: str) -> str:
    return f"attempt:{aid}"


def k_wrongs(uid: str) -> str:
    return f"u:{uid}:wrongs"


def k_notes(uid: str) -> str:
    return f"u:{uid}:notes"


def k_vocab(uid: str) -> str:
    return f"u:{uid}:vocab"


def k_route_progress(uid: str) -> str:
    return f"u:{uid}:route_progress"


def k_video_progress(uid: str) -> str:
    return f"u:{uid}:video_progress"


def k_activity(uid: str) -> str:
    return f"u:{uid}:activity"


def k_plan(uid: str, day: str | None = None) -> str:
    return f"u:{uid}:plan:{day or today_str()}"


def k_ai_sessions(uid: str) -> str:
    return f"u:{uid}:ai:sessions"


def k_ai_messages(uid: str, sid: str) -> str:
    return f"u:{uid}:ai:messages:{sid}"


# ------------------------------------------------------------------ activity

async def record_activity(uid: str, *, minutes: float = 0, questions: int = 0, videos: int = 0, notes: int = 0, day: str | None = None) -> None:
    day = day or today_str()
    key = k_activity(uid)
    current = await store.hget_json(key, day, default=None) or {"minutes": 0, "questions": 0, "videos": 0, "notes": 0}
    current["minutes"] = round(float(current.get("minutes", 0)) + minutes, 1)
    current["questions"] = int(current.get("questions", 0)) + questions
    current["videos"] = int(current.get("videos", 0)) + videos
    current["notes"] = int(current.get("notes", 0)) + notes
    await store.hset_json(key, day, current)


# ------------------------------------------------------------------ attempts

def attempt_summary(att: dict) -> dict:
    res = att.get("result") or {}
    return {
        "id": att["id"],
        "paperId": att.get("paperId"),
        "paperTitle": att.get("paperTitle"),
        "subject": att.get("subject"),
        "subjectName": att.get("subjectName"),
        "mode": att.get("mode"),
        "questionId": att.get("questionId"),
        "questionNumber": att.get("questionNumber"),
        "status": att.get("status"),
        "startedAt": att.get("startedAt"),
        "submittedAt": att.get("submittedAt"),
        "elapsedSec": att.get("elapsedSec", 0),
        "score": res.get("score"),
        "totalScore": res.get("totalScore"),
        "accuracy": res.get("accuracy"),
        "correctCount": res.get("correctCount"),
        "totalCount": res.get("totalCount"),
        "scoreRate": res.get("scoreRate"),
        "scoreLevel": (res.get("report") or {}).get("scoreLevel") if att.get("mode") == "paper" else None,
    }


async def list_attempts(uid: str, limit: int = 50, completed_only: bool = False) -> list[dict]:
    await persistence.hydrate_attempts(uid)
    ids = await store.r.lrange(k_attempts(uid), 0, limit * 2 - 1)
    if not ids:
        return []
    pipe = store.r.pipeline()
    for aid in ids:
        pipe.get(k_attempt(aid))
    raws = await pipe.execute()
    out: list[dict] = []
    for raw in raws:
        if not raw:
            continue
        try:
            att = json.loads(raw)
        except Exception:
            continue
        if completed_only and att.get("status") != "completed":
            continue
        out.append(att)
        if len(out) >= limit:
            break
    return out


async def get_attempt(uid: str, aid: str) -> dict:
    att = await store.get_json(k_attempt(aid))
    if not att and settings_mysql_enabled():
        att = await db.attempt_get(uid, aid)
        if att:
            await store.set_json(k_attempt(aid), att)
    if not att or att.get("userId") != uid:
        raise HTTPException(status_code=404, detail="做题记录不存在")
    return att


def grade_attempt(paper: dict, attempt: dict, answers: dict[str, Any], elapsed_sec: int, video_titles: dict[str, str]) -> dict:
    mode = attempt["mode"]
    single_qid = attempt.get("questionId")
    items: list[dict] = []
    for q in paper.get("questions", []):
        if mode == "single" and q["id"] != single_qid:
            continue
        raw = answers.get(q["id"]) if isinstance(answers, dict) else None
        if raw is None and isinstance(answers, dict):
            raw = answers.get(q["id"], "")
        grade = pg.grade_question(q, raw)
        user_display = pg.format_user_answer(q, raw)
        analysis = pg.analyze_error(q, raw, grade, video_titles.get(q.get("videoId") or ""))
        items.append({
            "questionId": q["id"],
            "number": q.get("number"),
            "section": q.get("section"),
            "type": q.get("type"),
            "stem": q.get("stem"),
            "options": q.get("options", []),
            "passageId": q.get("passageId"),
            "subSubject": q.get("subSubject"),
            "subSubjectName": SUB_SHORT.get(q.get("subSubject", ""), q.get("module", "")),
            "module": q.get("module"),
            "knowledgePoints": q.get("knowledgePoints", []),
            "difficulty": q.get("difficulty"),
            "videoId": q.get("videoId"),
            "videoTitle": video_titles.get(q.get("videoId") or "", ""),
            "userAnswer": user_display,
            "correctAnswer": str(q.get("answer", "")),
            "isCorrect": grade["isCorrect"],
            "scoreAwarded": grade["scoreAwarded"],
            "maxScore": grade["maxScore"],
            "coverage": grade["coverage"],
            "matchedPoints": grade["matchedPoints"],
            "missedPoints": grade["missedPoints"],
            "explanation": q.get("explanation", {}),
            "errorType": analysis["errorType"],
            "aiAnalysis": analysis,
        })

    total_count = len(items)
    correct_count = sum(1 for i in items if i["isCorrect"])
    total_score = round(sum(i["maxScore"] for i in items), 1)
    score = round(sum(i["scoreAwarded"] for i in items), 1)
    result: dict[str, Any] = {
        "mode": mode,
        "score": score,
        "totalScore": total_score,
        "correctCount": correct_count,
        "totalCount": total_count,
        "accuracy": round(correct_count / total_count, 3) if total_count else 0.0,
        "scoreRate": round(score / total_score, 3) if total_score else 0.0,
        "durationSec": elapsed_sec,
        "items": items,
        "report": None,
        "microLesson": None,
    }
    if mode == "paper":
        result["report"] = pg.build_paper_report(paper, items, elapsed_sec, video_titles)
    else:
        result["microLesson"] = pg.build_micro_lesson(paper_q(paper, single_qid))
    return result


def paper_q(paper: dict, qid: str | None) -> dict:
    for q in paper.get("questions", []):
        if q["id"] == qid:
            return q
    raise HTTPException(status_code=404, detail="题目不存在")


async def apply_result_effects(uid: str, attempt: dict, result: dict, *, activity_day: str | None = None, add_activity: bool = True) -> None:
    # 错题本：答错收录 / 已收录题目答对累计练习次数与掌握度
    wrong_key = k_wrongs(uid)
    ts = attempt.get("submittedAt") or now_iso()
    paper_meta = {
        "paperId": attempt.get("paperId"),
        "paperTitle": attempt.get("paperTitle"),
        "subject": attempt.get("subject"),
        "subjectName": attempt.get("subjectName"),
    }
    for item in result.get("items", []):
        is_correct = bool(item.get("isCorrect"))
        qid = item["questionId"]
        await persistence.persist_wrong(uid, paper_meta, item, is_correct, ts)
        prev = await store.hget_json(wrong_key, qid)
        if not is_correct:
            doc = prev or {}
            doc.update({
                "questionId": qid,
                "paperId": attempt.get("paperId"),
                "paperTitle": attempt.get("paperTitle"),
                "subject": attempt.get("subject"),
                "type": item.get("type"),
                "difficulty": item.get("difficulty"),
                "subSubject": item.get("subSubject"),
                "subSubjectName": item.get("subSubjectName"),
                "module": item.get("module"),
                "number": item.get("number"),
                "knowledgePoints": item.get("knowledgePoints", []),
                "stem": item.get("stem"),
                "options": item.get("options", []),
                "userAnswer": item.get("userAnswer"),
                "correctAnswer": item.get("correctAnswer"),
                "explanation": item.get("explanation") or {},
                "errorType": item.get("errorType"),
                "occurrenceCount": int(doc.get("occurrenceCount") or 0) + 1,
                "practiceCount": int(doc.get("practiceCount") or 0) + 1,
                "correctStreak": 0,
                "mastered": False,
                "firstWrongAt": doc.get("firstWrongAt") or ts,
                "lastWrongAt": ts,
                "lastPracticedAt": ts,
                "note": doc.get("note", ""),
            })
            await store.hset_json(wrong_key, qid, doc)
        elif prev:
            prev["practiceCount"] = int(prev.get("practiceCount") or 0) + 1
            prev["correctStreak"] = int(prev.get("correctStreak") or 0) + 1
            prev["lastPracticedAt"] = ts
            prev["userAnswer"] = item.get("userAnswer")
            if prev["correctStreak"] >= 2:
                prev["mastered"] = True
            await store.hset_json(wrong_key, qid, prev)
    if add_activity:
        minutes = round((result.get("durationSec") or 0) / 60, 1)
        await record_activity(
            uid,
            minutes=minutes,
            questions=len(result.get("items", [])),
            day=activity_day,
        )


# ------------------------------------------------------------------ wrong book

DIFFICULTY_RANK = {"基础": 0, "简单": 0, "容易": 0, "中等": 1, "适中": 1, "较难": 2, "困难": 2, "难": 2}
WRONG_TYPE_NAMES = {"single": "单选题", "multi": "多选题", "fill": "填空题", "essay": "主观题"}


def difficulty_rank(value: str | None) -> int:
    return DIFFICULTY_RANK.get((value or "").strip(), 1)


def _normalize_wrong(raw: dict) -> dict:
    return {
        "questionId": raw.get("questionId", ""),
        "paperId": raw.get("paperId", ""),
        "paperTitle": raw.get("paperTitle", ""),
        "subject": raw.get("subject", ""),
        "type": raw.get("type", ""),
        "difficulty": raw.get("difficulty", ""),
        "subSubject": raw.get("subSubject", ""),
        "subSubjectName": raw.get("subSubjectName", ""),
        "module": raw.get("module", ""),
        "knowledgePoints": raw.get("knowledgePoints") or [],
        "stem": raw.get("stem", ""),
        "options": raw.get("options") or [],
        "userAnswer": raw.get("userAnswer", ""),
        "correctAnswer": raw.get("correctAnswer", ""),
        "explanation": raw.get("explanation") or {},
        "errorType": raw.get("errorType", ""),
        "occurrenceCount": int(raw.get("occurrenceCount") or 0),
        "practiceCount": int(raw.get("practiceCount") or raw.get("occurrenceCount") or 0),
        "correctStreak": int(raw.get("correctStreak") or 0),
        "mastered": bool(raw.get("mastered")),
        "firstWrongAt": raw.get("firstWrongAt") or raw.get("lastAt") or "",
        "lastWrongAt": raw.get("lastWrongAt") or raw.get("lastAt") or "",
        "lastPracticedAt": raw.get("lastPracticedAt") or raw.get("lastAt") or "",
        "note": raw.get("note", ""),
    }


async def list_wrongs(
    uid: str,
    *,
    subject: str | None = None,
    q: str | None = None,
    qtype: str | None = None,
    difficulty: str | None = None,
    mastered: str | None = None,
    sort: str = "default",
) -> dict:
    # Redis 优先（缓存层）；缓存缺失时从 MySQL 回源并回填
    await persistence.hydrate_wrongs(uid)
    raw = await store.hgetall_json(k_wrongs(uid))
    source = "redis"
    if raw:
        rows = [_normalize_wrong(v) for v in raw.values()]
        if subject:
            rows = [r for r in rows if r.get("subject") == subject]
    else:
        rows = [_normalize_wrong(r) for r in await db.wrong_list(uid, subject)]
        source = "mysql"
    if q:
        kw = q.strip().lower()
        def hit(r: dict) -> bool:
            hay = " ".join([
                r.get("stem", ""), r.get("paperTitle", ""), r.get("module", ""),
                " ".join(r.get("knowledgePoints") or []), r.get("note", ""),
            ]).lower()
            return kw in hay
        rows = [r for r in rows if hit(r)]
    if qtype:
        rows = [r for r in rows if r.get("type") == qtype]
    if difficulty:
        rows = [r for r in rows if r.get("difficulty") == difficulty]
    if mastered in {"true", "1", "yes"}:
        rows = [r for r in rows if r.get("mastered")]
    elif mastered in {"false", "0", "no"}:
        rows = [r for r in rows if not r.get("mastered")]

    if sort == "recent":
        rows.sort(key=lambda r: r.get("lastWrongAt", ""), reverse=True)
    elif sort == "wrong":
        rows.sort(key=lambda r: (-r.get("occurrenceCount", 0), difficulty_rank(r.get("difficulty"))))
    elif sort == "practice":
        rows.sort(key=lambda r: (-r.get("practiceCount", 0), difficulty_rank(r.get("difficulty"))))
    else:
        # 默认：按科目 → 难度从易到难 → 错题次数多优先
        rows.sort(key=lambda r: (
            SUBJECT_ORDER.index(r.get("subject", "")) if r.get("subject") in SUBJECT_ORDER else 9,
            difficulty_rank(r.get("difficulty")),
            -r.get("occurrenceCount", 0),
            r.get("questionId", ""),
        ))

    by_subject: dict[str, int] = {s: 0 for s in SUBJECT_ORDER}
    by_type: dict[str, int] = {}
    by_difficulty: dict[str, int] = {}
    for r in rows:
        s = r.get("subject") or ""
        by_subject[s] = by_subject.get(s, 0) + 1
        t = r.get("type") or ""
        by_type[t] = by_type.get(t, 0) + 1
        d = r.get("difficulty") or "未标注"
        by_difficulty[d] = by_difficulty.get(d, 0) + 1

    # 全量统计（不受筛选影响）
    all_rows = rows
    stats = {
        "total": len(all_rows),
        "mastered": sum(1 for r in all_rows if r.get("mastered")),
        "unmastered": sum(1 for r in all_rows if not r.get("mastered")),
        "totalWrongTimes": sum(r.get("occurrenceCount", 0) for r in all_rows),
        "totalPractice": sum(r.get("practiceCount", 0) for r in all_rows),
        "bySubject": by_subject,
        "byType": by_type,
        "byDifficulty": by_difficulty,
    }
    return {
        "items": rows,
        "total": len(rows),
        "stats": stats,
        "typeNames": WRONG_TYPE_NAMES,
        "sortedBy": sort,
        "source": source,
    }


async def patch_wrong(uid: str, question_id: str, *, mastered: bool | None = None, note: str | None = None) -> dict:
    updated = await persistence.patch_wrong(uid, question_id, mastered=mastered, note=note)
    key = k_wrongs(uid)
    local = await store.hget_json(key, question_id)
    if local is not None:
        if mastered is not None:
            local["mastered"] = mastered
            local["correctStreak"] = max(int(local.get("correctStreak") or 0), 2) if mastered else 0
        if note is not None:
            local["note"] = note[:500]
        await store.hset_json(key, question_id, local)
    if updated is None and local is not None:
        updated = _normalize_wrong(local)
    if updated is None:
        raise HTTPException(status_code=404, detail="错题不存在")
    return _normalize_wrong(updated)


async def remove_wrong(uid: str, question_id: str) -> bool:
    removed = await persistence.delete_wrong(uid, question_id)
    if await store.r.hexists(k_wrongs(uid), question_id):
        await store.r.hdel(k_wrongs(uid), question_id)
        removed = True
    if not removed:
        raise HTTPException(status_code=404, detail="错题不存在")
    return True


async def get_wrong(uid: str, question_id: str) -> dict:
    raw = await store.hget_json(k_wrongs(uid), question_id)
    if raw:
        return _normalize_wrong(raw)
    await persistence.hydrate_wrongs(uid)
    raw = await store.hget_json(k_wrongs(uid), question_id)
    if raw:
        return _normalize_wrong(raw)
    rows = await db.wrong_list(uid)
    for r in rows:
        if r.get("questionId") == question_id:
            return _normalize_wrong(r)
    raise HTTPException(status_code=404, detail="错题不存在")


async def redo_wrong(uid: str, question_id: str, answer: Any, elapsed_sec: int | None = None) -> dict:
    """错题本独立重做：即时判分、更新练习/出错次数与掌握度，不进入试卷练习历史。"""
    item = await get_wrong(uid, question_id)
    qtype = item.get("type") or ("single" if item.get("options") else "essay")
    question = {
        "id": question_id, "type": qtype, "stem": item.get("stem", ""),
        "options": item.get("options") or [], "answer": item.get("correctAnswer", ""),
        "explanation": item.get("explanation") or {}, "knowledgePoints": item.get("knowledgePoints") or [],
        "score": 2 if qtype == "single" else (4 if qtype == "fill" else 10),
    }
    grade = pg.grade_question(question, answer)
    user_display = pg.format_user_answer(question, answer)
    analysis = pg.analyze_error(question, answer, grade)
    ts = now_iso()
    effect_item = {
        "questionId": question_id, "isCorrect": grade["isCorrect"], "type": qtype,
        "difficulty": item.get("difficulty") or "中等", "subSubject": item.get("subSubject", ""),
        "subSubjectName": item.get("subSubjectName", ""), "module": item.get("module", ""),
        "knowledgePoints": item.get("knowledgePoints") or [], "stem": item.get("stem", ""),
        "options": item.get("options") or [], "userAnswer": user_display,
        "correctAnswer": str(item.get("correctAnswer", "")), "explanation": item.get("explanation") or {},
        "errorType": analysis.get("errorType", "概念不清"),
    }
    fake_attempt = {
        "paperId": item.get("paperId") or f"wrong:{question_id}",
        "paperTitle": item.get("paperTitle") or "错题重做",
        "subject": item.get("subject"),
        "subjectName": item.get("subjectName") or SUBJECT_NAMES.get(item.get("subject") or "", ""),
        "submittedAt": ts,
    }
    await apply_result_effects(uid, fake_attempt, {"items": [effect_item]}, add_activity=False)
    updated = await get_wrong(uid, question_id)
    return {
        "questionId": question_id, "isCorrect": grade["isCorrect"], "scoreAwarded": grade["scoreAwarded"],
        "maxScore": grade["maxScore"], "userAnswer": user_display, "correctAnswer": item.get("correctAnswer", ""),
        "explanation": item.get("explanation") or {}, "aiAnalysis": analysis,
        "elapsedSec": int(elapsed_sec or 0), "item": updated,
    }


# ------------------------------------------------------------------ notes

async def list_notes(uid: str, subject: str | None = None, q: str | None = None, source_type: str | None = None) -> list[dict]:
    await persistence.hydrate_notes(uid)
    raw = await store.hgetall_json(k_notes(uid))
    notes = list(raw.values())
    if subject:
        notes = [n for n in notes if n.get("subject") == subject]
    if source_type:
        notes = [n for n in notes if (n.get("source") or {}).get("type") == source_type]
    if q:
        kw = q.strip().lower()
        def hit(n: dict) -> bool:
            hay = " ".join([n.get("title", ""), n.get("content", ""), " ".join(n.get("tags", [])), (n.get("source") or {}).get("title", "")]).lower()
            return kw in hay
        notes = [n for n in notes if hit(n)]
    notes.sort(key=lambda n: n.get("updatedAt", ""), reverse=True)
    return notes


async def get_note(uid: str, note_id: str) -> dict:
    note = await store.hget_json(k_notes(uid), note_id)
    if not note:
        await persistence.hydrate_notes(uid)
        note = await store.hget_json(k_notes(uid), note_id)
    if not note:
        raise HTTPException(status_code=404, detail="笔记不存在")
    return note


# ------------------------------------------------------------------ vocab

VOCAB_STATUSES = ["生疏", "熟悉", "掌握"]


def vocab_stats(vocab: dict[str, dict]) -> dict:
    counts = Counter(v.get("status", "生疏") for v in vocab.values())
    return {
        "total": len(vocab),
        "生疏": counts.get("生疏", 0),
        "熟悉": counts.get("熟悉", 0),
        "掌握": counts.get("掌握", 0),
    }


async def list_vocab(uid: str, status: str | None = None, q: str | None = None) -> dict:
    await persistence.hydrate_vocab(uid)
    raw = await store.hgetall_json(k_vocab(uid))
    items = list(raw.values())
    if status:
        items = [v for v in items if v.get("status") == status]
    if q:
        kw = q.strip().lower()
        items = [v for v in items if kw in v.get("word", "").lower() or kw in v.get("meaning", "").lower()]
    items.sort(key=lambda v: v.get("addedAt", ""), reverse=True)
    return {"items": items, "stats": vocab_stats(raw)}


async def add_or_update_vocab(uid: str, word: str, info: dict, source: dict | None = None) -> dict:
    key = k_vocab(uid)
    w = word.strip().lower()
    if not w:
        raise HTTPException(status_code=400, detail="单词不能为空")
    existing = await store.hget_json(key, w)
    if existing:
        # 已存在：更新来源信息，但不覆盖掌握度
        for f in ("phonetic", "pos", "meaning", "example", "common", "contextMeaning"):
            if info.get(f):
                existing[f] = info[f]
        if info.get("commonMeanings"):
            existing["commonMeanings"] = info["commonMeanings"]
        if source:
            existing.setdefault("sources", [])
            if source not in existing["sources"]:
                existing["sources"].append(source)
        existing["lastSeenAt"] = now_iso()
        await store.hset_json(key, w, existing)
        await persistence.persist_vocab(uid, existing)
        return existing
    doc = {
        "word": w,
        "displayWord": info.get("displayWord") or word.strip(),
        "phonetic": info.get("phonetic", ""),
        "pos": info.get("pos", ""),
        "meaning": info.get("meaning", ""),
        "example": info.get("example", ""),
        "common": info.get("common", ""),
        "commonMeanings": info.get("commonMeanings") or [],
        "contextMeaning": info.get("contextMeaning", ""),
        "status": "生疏",
        "addedAt": now_iso(),
        "lastSeenAt": now_iso(),
        "reviewCount": 0,
        "lastReviewedAt": None,
        "sources": [source] if source else [],
    }
    await store.hset_json(key, w, doc)
    await persistence.persist_vocab(uid, doc)
    return doc


# ------------------------------------------------------------------ aggregates

def aggregate_attempts(attempts: list[dict]) -> dict:
    kp_stats: dict[str, dict] = defaultdict(lambda: {"total": 0, "correct": 0, "wrong": 0, "numbers": []})
    module_stats: dict[str, dict] = defaultdict(lambda: {"total": 0, "correct": 0, "wrong": 0, "numbers": [], "subject": ""})
    error_counter: Counter = Counter()
    wrong_items: list[dict] = []
    for att in attempts:
        res = att.get("result") or {}
        for item in res.get("items", []):
            module = item.get("module") or item.get("subSubjectName") or "综合"
            ms = module_stats[module]
            ms["total"] += 1
            ms["subject"] = att.get("subject") or ms["subject"]
            if item["isCorrect"]:
                ms["correct"] += 1
            else:
                ms["wrong"] += 1
                ms["numbers"].append(item.get("number"))
            for kp in item.get("knowledgePoints") or [module]:
                ks = kp_stats[kp]
                ks["total"] += 1
                if item["isCorrect"]:
                    ks["correct"] += 1
                else:
                    ks["wrong"] += 1
                    ks["numbers"].append(item.get("number"))
            if not item["isCorrect"]:
                et = item.get("errorType") or "概念不清"
                error_counter[et] += 1
                wrong_items.append({
                    "attemptId": att.get("id"),
                    "paperId": att.get("paperId"),
                    "paperTitle": att.get("paperTitle"),
                    "subject": att.get("subject"),
                    "questionId": item["questionId"],
                    "number": item.get("number"),
                    "stem": item.get("stem", ""),
                    "userAnswer": item.get("userAnswer", ""),
                    "correctAnswer": item.get("correctAnswer", ""),
                    "errorType": et,
                    "knowledgePoints": item.get("knowledgePoints", []),
                    "approach": (item.get("explanation") or {}).get("approach", ""),
                    "pitfalls": (item.get("explanation") or {}).get("pitfalls", ""),
                    "suggestion": (item.get("aiAnalysis") or {}).get("suggestion", ""),
                })

    weak_points = []
    for name, ks in kp_stats.items():
        if ks["wrong"] > 0:
            acc = ks["correct"] / ks["total"]
            if acc < 0.85:
                weak_points.append({
                    "name": name,
                    "accuracy": round(acc, 3),
                    "wrongCount": ks["wrong"],
                    "total": ks["total"],
                    "numbers": sorted(set(ks["numbers"])),
                })
    weak_points.sort(key=lambda x: (x["accuracy"], -x["wrongCount"]))

    weak_directions = []
    for name, ms in module_stats.items():
        acc = ms["correct"] / ms["total"] if ms["total"] else 0.0
        level = "稳固" if acc >= 0.8 else ("待加强" if acc >= 0.6 else "薄弱")
        weak_directions.append({
            "name": name,
            "accuracy": round(acc, 3),
            "correct": ms["correct"],
            "total": ms["total"],
            "wrongNumbers": sorted(set(ms["numbers"])),
            "level": level,
            "subject": ms["subject"],
        })
    weak_directions.sort(key=lambda x: x["accuracy"])
    error_types = [{"type": k, "count": v} for k, v in error_counter.most_common()]
    return {
        "weakPoints": weak_points[:8],
        "weakDirections": weak_directions[:8],
        "errorTypes": error_types,
        "wrongItems": wrong_items[:20],
    }


def compute_streak(activity: dict[str, dict]) -> int:
    def active(day: date) -> bool:
        a = activity.get(day.isoformat()) or {}
        return (a.get("minutes") or 0) > 0 or (a.get("questions") or 0) > 0

    today = date.today()
    start = today if active(today) else today - timedelta(days=1)
    if not active(start):
        return 0
    streak = 0
    cur = start
    while active(cur):
        streak += 1
        cur -= timedelta(days=1)
    return streak


def build_weekly_activity(activity: dict[str, dict]) -> list[dict]:
    today = date.today()
    out = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        a = activity.get(d.isoformat()) or {}
        out.append({
            "date": d.isoformat(),
            "label": "今天" if offset == 0 else WEEKDAYS[d.weekday()],
            "shortDate": f"{d.month}/{d.day}",
            "minutes": int(a.get("minutes", 0) or 0),
            "questions": int(a.get("questions", 0) or 0),
            "videos": int(a.get("videos", 0) or 0),
        })
    return out


def flatten_track_nodes(track: dict) -> list[dict]:
    nodes = []
    for stage in track.get("stages", []):
        for node in stage.get("nodes", []):
            n = dict(node)
            n["stageId"] = stage["id"]
            n["stageName"] = stage["name"]
            n["trackId"] = track["id"]
            n["trackShortName"] = track.get("shortName")
            n["subject"] = track.get("subject")
            nodes.append(n)
    return nodes


async def ensure_plan(uid: str, user: dict, *, weak_points: list[dict], weak_directions: list[dict]) -> list[dict]:
    key = k_plan(uid)
    existing = await store.get_json(key)
    if existing:
        return existing
    routes = (await catalog.routes()).get("tracks", [])
    videos = await catalog.videos()
    route_progress = await store.hgetall_json(k_route_progress(uid))
    video_progress = await store.hgetall_json(k_video_progress(uid))
    tasks: list[dict] = []

    # 1) 学习路线：优先选择完成率最低的路线中的下一个未完成节点
    best_track, best_node, best_ratio = None, None, 2.0
    for track in routes:
        nodes = flatten_track_nodes(track)
        if not nodes:
            continue
        done = sum(1 for n in nodes if n["id"] in route_progress)
        ratio = done / len(nodes)
        next_node = next((n for n in nodes if n["id"] not in route_progress), None)
        if next_node and ratio < best_ratio:
            best_track, best_node, best_ratio = track, next_node, ratio
    if best_track and best_node:
        tasks.append({
            "id": "plan-route",
            "kind": "route",
            "title": best_node["title"],
            "subtitle": f"{best_track['shortName']} · {best_node['stageName']} · {best_node['hours']} 学时",
            "subject": best_track["subject"],
            "refId": best_node["id"],
            "routeId": best_track["id"],
            "durationMin": 45,
            "done": False,
        })

    # 2) 视频精讲：优先薄弱科目中尚未完成的视频
    weak_subjects = [d["subject"] for d in weak_directions if d.get("subject")]
    done_videos = {vid for vid, vp in video_progress.items() if vp.get("completed")}
    chosen_video = None
    for subj in weak_subjects + ["408", "math", "english", "politics"]:
        chosen_video = next((v for v in videos if v["subject"] == subj and v["id"] not in done_videos), None)
        if chosen_video:
            break
    if chosen_video:
        tasks.append({
            "id": "plan-video",
            "kind": "video",
            "title": chosen_video["title"],
            "subtitle": f"{chosen_video['instructor']} · {chosen_video['durationLabel']} · 课后 {chosen_video.get('questionCount', 2)} 题",
            "subject": chosen_video["subject"],
            "refId": chosen_video["id"],
            "durationMin": min(chosen_video.get("durationMin", 25), 35),
            "done": False,
        })

    # 3) 薄弱点专项
    if weak_points:
        wp = weak_points[0]
        wp_subject = "408"
        # 根据错题记录反查学科
        attempts = await list_attempts(uid, limit=10, completed_only=True)
        for att in attempts:
            for item in (att.get("result") or {}).get("items", []):
                if not item["isCorrect"] and wp["name"] in (item.get("knowledgePoints") or []):
                    wp_subject = att.get("subject") or wp_subject
                    break
            else:
                continue
            break
        tasks.append({
            "id": "plan-practice",
            "kind": "practice",
            "title": f"{wp['name']} · 专项补强",
            "subtitle": "回看对应精讲 + 5 道同类题 + 错题重做",
            "subject": wp_subject,
            "refId": wp["name"],
            "durationMin": 30,
            "done": False,
        })
    else:
        tasks.append({
            "id": "plan-practice",
            "kind": "practice",
            "title": "真题精编 · 限时训练",
            "subtitle": "任选一套真题精编，完成并查看 AI 报告",
            "subject": "408",
            "refId": "",
            "durationMin": 45,
            "done": False,
        })
    await store.set_json(key, tasks)
    return tasks


async def get_dashboard(uid: str, user: dict) -> dict:
    routes = (await catalog.routes()).get("tracks", [])
    videos = await catalog.videos()
    route_progress = await store.hgetall_json(k_route_progress(uid))
    video_progress = await store.hgetall_json(k_video_progress(uid))
    activity = await store.hgetall_json(k_activity(uid))
    notes = await store.hgetall_json(k_notes(uid))
    vocab = await store.hgetall_json(k_vocab(uid))
    attempts = await list_attempts(uid, limit=60)
    completed = [a for a in attempts if a.get("status") == "completed"]
    agg = aggregate_attempts(completed)

    all_items = [item for att in completed for item in (att.get("result") or {}).get("items", [])]
    total_q = len(all_items)
    correct_q = sum(1 for i in all_items if i.get("isCorrect"))
    accuracy = round(correct_q / total_q, 3) if total_q else 0.0
    completed_papers = [a for a in completed if a.get("mode") == "paper"]
    total_minutes = round(sum(float(a.get("minutes", 0) or 0) for a in activity.values()), 1)
    study_days = sum(1 for a in activity.values() if (a.get("minutes") or 0) > 0 or (a.get("questions") or 0) > 0)
    weekly = build_weekly_activity(activity)
    today_act = activity.get(today_str()) or {"minutes": 0, "questions": 0, "videos": 0, "notes": 0}
    goal_minutes = int(user.get("dailyGoalMinutes") or 300)

    # 学科进度
    subjects = []
    for sid in ["408", "math", "english", "politics"]:
        sub_tracks = [t for t in routes if t.get("subject") == sid]
        nodes = [n for t in sub_tracks for n in flatten_track_nodes(t)]
        done_nodes = sum(1 for n in nodes if n["id"] in route_progress)
        progress = round(done_nodes / len(nodes) * 100) if nodes else 0
        sub_items = [i for a in completed if a.get("subject") == sid for i in (a.get("result") or {}).get("items", [])]
        sub_correct = sum(1 for i in sub_items if i.get("isCorrect"))
        sub_acc = round(sub_correct / len(sub_items), 3) if sub_items else 0.0
        kp_wrong: Counter = Counter()
        for i in sub_items:
            if not i.get("isCorrect"):
                for kp in i.get("knowledgePoints") or []:
                    kp_wrong[kp] += 1
        weak = kp_wrong.most_common(1)[0][0] if kp_wrong else ""
        subjects.append({
            "id": sid,
            "name": SUBJECT_NAMES[sid],
            "progress": progress,
            "accuracy": sub_acc,
            "questions": len(sub_items),
            "doneNodes": done_nodes,
            "totalNodes": len(nodes),
            "weakPoint": weak,
            "hasData": len(sub_items) > 0,
        })

    plan = await ensure_plan(uid, user, weak_points=agg["weakPoints"], weak_directions=agg["weakDirections"])

    # 推荐视频
    weak_subject_ids = [d["subject"] for d in agg["weakDirections"] if d.get("subject")]
    completed_video_ids = {vid for vid, vp in video_progress.items() if vp.get("completed")}
    recommended = []
    for subj in weak_subject_ids + ["408", "math", "english", "politics"]:
        for v in videos:
            if v["subject"] == subj and v["id"] not in completed_video_ids and all(r["id"] != v["id"] for r in recommended):
                recommended.append({
                    "id": v["id"], "title": v["title"], "subject": v["subject"], "subjectName": v["subjectName"],
                    "instructor": v["instructor"], "durationLabel": v["durationLabel"], "difficulty": v["difficulty"],
                    "rating": v.get("rating"), "questionCount": v.get("questionCount", 0),
                    "reason": "薄弱方向推荐" if subj in weak_subject_ids else "高频精讲",
                })
            if len(recommended) >= 3:
                break
        if len(recommended) >= 3:
            break

    today_str_iso = user.get("examDate") or "2027-12-25"
    try:
        days_to_exam = max(0, (date.fromisoformat(today_str_iso) - date.today()).days)
    except Exception:
        days_to_exam = 0

    if agg["weakPoints"]:
        top = agg["weakPoints"][0]
        ai_tip = f"最近「{top['name']}」出错较多（{top['wrongCount']}/{top['total']}），今天优先回看对应精讲并重做错题。"
    elif total_q == 0:
        ai_tip = "还没有做题记录。建议从一套 2026 真题精编开始，系统会自动生成错因分析与薄弱点报告。"
    else:
        ai_tip = "目前整体掌握良好，保持每日限时训练，并开始下一套真题。"

    week_questions = sum(d["questions"] for d in weekly)
    return {
        "user": {k: v for k, v in user.items() if k not in {"passwordHash", "salt"}},
        "daysToExam": days_to_exam,
        "stats": {
            "studyDays": study_days,
            "totalMinutes": total_minutes,
            "streak": compute_streak(activity),
            "questionsDone": total_q,
            "accuracy": accuracy,
            "notesCount": len(notes),
            "vocabCount": len(vocab),
            "completedVideos": len(completed_video_ids),
            "completedPapers": len(completed_papers),
            "routeDone": len(route_progress),
            "weekMinutes": sum(d["minutes"] for d in weekly),
            "weekQuestions": week_questions,
            "weeklyGoalQuestions": int(user.get("weeklyGoalQuestions") or 120),
        },
        "today": {
            "date": today_str(),
            "minutes": int(today_act.get("minutes", 0) or 0),
            "questions": int(today_act.get("questions", 0) or 0),
            "videos": int(today_act.get("videos", 0) or 0),
            "notes": int(today_act.get("notes", 0) or 0),
            "goalMinutes": goal_minutes,
            "percent": min(100, round(int(today_act.get("minutes", 0) or 0) / goal_minutes * 100)) if goal_minutes else 0,
        },
        "plan": plan,
        "weekly": weekly,
        "subjects": subjects,
        "recentAttempts": [attempt_summary(a) for a in completed[:5]],
        "recommendedVideos": recommended,
        "weakPoints": agg["weakPoints"][:5],
        "weakDirections": agg["weakDirections"][:5],
        "aiTip": ai_tip,
    }


async def build_ai_context(uid: str, user: dict) -> dict:
    dashboard = await get_dashboard(uid, user)
    attempts = await list_attempts(uid, limit=30, completed_only=True)
    agg = aggregate_attempts(attempts)
    vocab = await store.hgetall_json(k_vocab(uid))
    wrong_data = await list_wrongs(uid)
    stats = dashboard["stats"]
    accuracy = stats.get("accuracy") or 0
    done = stats.get("questionsDone") or 0
    if done < 5:
        level = "起步阶段：做题样本较少，建议先完成单科基础题与 1 套真题"
    elif accuracy >= 0.85:
        level = "基础扎实：正确率 85% 以上，可提高难度与速度"
    elif accuracy >= 0.7:
        level = "稳步提升：正确率 70%—85%，重点补强薄弱知识点"
    elif accuracy >= 0.5:
        level = "基础建设中：正确率 50%—70%，需要回归精讲与错题"
    else:
        level = "基础薄弱：正确率低于 50%，建议从概念与例题重新打底"
    return {
        "user": {"name": user.get("name"), "targetSchoolName": user.get("targetSchoolName"), "targetMajor": user.get("targetMajor")},
        "stats": stats,
        "subjects": dashboard.get("subjects", []),
        "today": dashboard["today"],
        "weakPoints": agg["weakPoints"],
        "weakDirections": agg["weakDirections"],
        "errorTypes": agg["errorTypes"],
        "wrongItems": agg["wrongItems"],
        "wrongStats": wrong_data.get("stats", {}),
        "vocabStats": vocab_stats(vocab),
        "daysToExam": dashboard["daysToExam"],
        "targetSchool": user.get("targetSchoolName") or "",
        "schoolHits": [],
        "level": level,
    }


    # 供其他模块复用的轻量统计占位（当前未使用，保留说明避免误删）
