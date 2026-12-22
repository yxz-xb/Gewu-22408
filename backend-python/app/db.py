# -*- coding: utf-8 -*-
"""MySQL 持久化层：用户账号、错题本。

- 未配置 MYSQL_HOST 或连接失败时自动降级（由调用方回退到 Redis），保证本地预览可用。
- 使用 pymysql 同步驱动，经 asyncio.to_thread 包装，不阻塞事件循环。
"""
import asyncio
import json
import logging
import threading
import time
from typing import Any

from .config import settings

logger = logging.getLogger("yantu.db")

_UNSET = object()
_pymysql = _pymysql_error = None
_lock = threading.RLock()
_state: dict[str, Any] = {"ok": False, "checked_at": 0.0, "schema": False}
_RETRY_SECONDS = 15.0


def _driver():
    global _pymysql, _pymysql_error
    if _pymysql is None and _pymysql_error is None:
        with _lock:
            if _pymysql is None and _pymysql_error is None:
                try:
                    import pymysql  # type: ignore

                    _pymysql = pymysql
                except Exception as exc:  # pragma: no cover
                    _pymysql_error = exc
    if _pymysql_error is not None:
        raise RuntimeError(f"pymysql 不可用: {_pymysql_error}")
    return _pymysql


def _connect(with_db: bool = True, timeout: int = 4):
    pymysql = _driver()
    kwargs = dict(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=timeout,
        read_timeout=12,
        write_timeout=12,
        cursorclass=pymysql.cursors.DictCursor,
    )
    if with_db:
        kwargs["database"] = settings.mysql_database
    return pymysql.connect(**kwargs)


SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
      id VARCHAR(40) PRIMARY KEY,
      student_id VARCHAR(40) NOT NULL,
      name VARCHAR(64) NOT NULL DEFAULT '',
      school VARCHAR(128) NOT NULL DEFAULT '',
      email VARCHAR(128) NOT NULL DEFAULT '',
      password_hash VARCHAR(128) NOT NULL DEFAULT '',
      salt VARCHAR(64) NOT NULL DEFAULT '',
      avatar_color VARCHAR(16) NOT NULL DEFAULT '#C9502C',
      target_school_id VARCHAR(40) NOT NULL DEFAULT '',
      target_school_name VARCHAR(128) NOT NULL DEFAULT '',
      is_demo TINYINT(1) NOT NULL DEFAULT 0,
      data JSON NOT NULL,
      created_at VARCHAR(32) NOT NULL DEFAULT '',
      updated_at VARCHAR(32) NOT NULL DEFAULT '',
      UNIQUE KEY uq_users_student (student_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS wrong_questions (
      id BIGINT AUTO_INCREMENT PRIMARY KEY,
      user_id VARCHAR(40) NOT NULL,
      question_id VARCHAR(80) NOT NULL,
      paper_id VARCHAR(80) NOT NULL DEFAULT '',
      paper_title VARCHAR(255) NOT NULL DEFAULT '',
      subject VARCHAR(16) NOT NULL DEFAULT '',
      question_type VARCHAR(16) NOT NULL DEFAULT '',
      difficulty VARCHAR(20) NOT NULL DEFAULT '',
      sub_subject VARCHAR(32) NOT NULL DEFAULT '',
      module VARCHAR(64) NOT NULL DEFAULT '',
      knowledge_points JSON NULL,
      stem TEXT,
      options JSON NULL,
      user_answer TEXT,
      correct_answer TEXT,
      explanation JSON NULL,
      error_type VARCHAR(40) NOT NULL DEFAULT '',
      occurrence_count INT NOT NULL DEFAULT 1,
      practice_count INT NOT NULL DEFAULT 1,
      correct_streak INT NOT NULL DEFAULT 0,
      mastered TINYINT(1) NOT NULL DEFAULT 0,
      first_wrong_at VARCHAR(32) NOT NULL DEFAULT '',
      last_wrong_at VARCHAR(32) NOT NULL DEFAULT '',
      last_practiced_at VARCHAR(32) NOT NULL DEFAULT '',
      note TEXT,
      UNIQUE KEY uq_wrong_user_question (user_id, question_id),
      INDEX idx_wrong_user_subject (user_id, subject)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
]


_MIGRATIONS: list[tuple[str, list[str]]] = [
    ("0001_init", SCHEMA),
    ("0002_wrong_indexes", [
        "CREATE INDEX idx_wrong_user_mastered ON wrong_questions (user_id, mastered)",
        "CREATE INDEX idx_wrong_user_last ON wrong_questions (user_id, last_practiced_at)",
    ]),
]


def _ensure_schema():
    try:
        conn = _connect(with_db=True)
    except Exception as exc:  # noqa: BLE001
        # 数据库尚未创建：尝试用当前账号创建后重连
        try:
            with _connect(with_db=False) as root_conn:
                with root_conn.cursor() as cur:
                    cur.execute(
                        f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` "
                        "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
            conn = _connect(with_db=True)
        except Exception:
            raise exc
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(64) PRIMARY KEY, applied_at VARCHAR(32) NOT NULL)"
            )
            cur.execute("SELECT version FROM schema_migrations")
            applied = {row["version"] for row in cur.fetchall()}
            for version, statements in _MIGRATIONS:
                if version in applied:
                    continue
                for sql in statements:
                    cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (%s, %s)",
                    (version, time.strftime("%Y-%m-%dT%H:%M:%S")),
                )
                logger.info("applied db migration %s", version)
    _state["schema"] = True


def _available(force: bool = False) -> bool:
    if not settings.mysql_enabled:
        return False
    now = time.time()
    if not force and _state["checked_at"] and now - _state["checked_at"] < _RETRY_SECONDS:
        return bool(_state["ok"] and _state["schema"])
    with _lock:
        now = time.time()
        if not force and _state["checked_at"] and now - _state["checked_at"] < _RETRY_SECONDS:
            return bool(_state["ok"] and _state["schema"])
        try:
            _ensure_schema()
            _state.update(ok=True, schema=True)
        except Exception as exc:  # noqa: BLE001
            _state.update(ok=False, schema=False)
            logger.warning("MySQL 不可用，降级使用 Redis: %s", exc)
        _state["checked_at"] = time.time()
    return bool(_state["ok"] and _state["schema"])


def mysql_status() -> dict:
    return {
        "enabled": settings.mysql_enabled,
        "connected": bool(_state["ok"]),
        "database": settings.mysql_database if settings.mysql_enabled else "",
        "host": settings.mysql_host if settings.mysql_enabled else "",
    }


def ensure_schema_sync() -> bool:
    return _available(force=True)


# ------------------------------------------------------------------ users

def _decode_user(row: dict | None) -> dict | None:
    if not row:
        return None
    raw = row.get("data")
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", "ignore")
    if isinstance(raw, str):
        try:
            doc = json.loads(raw)
        except Exception:
            doc = {}
    elif isinstance(raw, dict):
        doc = dict(raw)
    else:
        doc = {}
    # 以列为准补齐关键字段，避免 data 与列不一致
    doc.setdefault("id", row.get("id"))
    for col, key in [
        ("student_id", "studentId"), ("name", "name"), ("school", "school"), ("email", "email"),
        ("password_hash", "passwordHash"), ("salt", "salt"), ("avatar_color", "avatarColor"),
        ("target_school_id", "targetSchoolId"), ("target_school_name", "targetSchoolName"),
    ]:
        if row.get(col) not in (None, "") or key not in doc:
            if row.get(col) not in (None, ""):
                doc[key] = row[col]
    doc["isDemo"] = bool(row.get("is_demo"))
    doc["createdAt"] = row.get("created_at") or doc.get("createdAt", "")
    doc["updatedAt"] = row.get("updated_at") or doc.get("updatedAt", "")
    return doc


def _user_get(uid: str) -> dict | None:
    if not _available():
        return None
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE id=%s", (uid,))
            return _decode_user(cur.fetchone())


def _user_get_by_student(student_id: str) -> dict | None:
    if not _available():
        return None
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE student_id=%s", (student_id,))
            return _decode_user(cur.fetchone())


def _user_save(user: dict) -> None:
    if not _available():
        return
    data = json.dumps(user, ensure_ascii=False)
    sql = """
    INSERT INTO users (id, student_id, name, school, email, password_hash, salt, avatar_color,
                       target_school_id, target_school_name, is_demo, data, created_at, updated_at)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      student_id=VALUES(student_id), name=VALUES(name), school=VALUES(school), email=VALUES(email),
      password_hash=VALUES(password_hash), salt=VALUES(salt), avatar_color=VALUES(avatar_color),
      target_school_id=VALUES(target_school_id), target_school_name=VALUES(target_school_name),
      is_demo=VALUES(is_demo), data=VALUES(data), updated_at=VALUES(updated_at)
    """
    params = (
        user.get("id", ""), user.get("studentId", ""), user.get("name", ""), user.get("school", ""),
        user.get("email", ""), user.get("passwordHash", ""), user.get("salt", ""), user.get("avatarColor", "#C9502C"),
        user.get("targetSchoolId", ""), user.get("targetSchoolName", ""), 1 if user.get("isDemo") else 0,
        data, user.get("createdAt", ""), user.get("updatedAt", ""),
    )
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)


# ------------------------------------------------------------------ wrong questions

_WRONG_COLS = (
    "user_id", "question_id", "paper_id", "paper_title", "subject", "question_type", "difficulty",
    "sub_subject", "module", "knowledge_points", "stem", "options", "user_answer", "correct_answer",
    "explanation", "error_type", "occurrence_count", "practice_count", "correct_streak", "mastered",
    "first_wrong_at", "last_wrong_at", "last_practiced_at", "note",
)


def _wrong_row_out(row: dict) -> dict:
    out = {}
    for key, val in row.items():
        if key in ("knowledge_points", "options", "explanation"):
            if isinstance(val, (bytes, bytearray)):
                val = val.decode("utf-8", "ignore")
            if isinstance(val, str):
                try:
                    val = json.loads(val)
                except Exception:
                    val = None if key != "knowledge_points" else []
            out[key] = val
        elif key == "mastered":
            out[key] = bool(val)
        elif key == "id":
            continue
        else:
            out[key] = val
    # camelCase for frontend
    return {
        "userId": out.get("user_id", ""),
        "questionId": out.get("question_id", ""),
        "paperId": out.get("paper_id", ""),
        "paperTitle": out.get("paper_title", ""),
        "subject": out.get("subject", ""),
        "type": out.get("question_type", ""),
        "difficulty": out.get("difficulty", ""),
        "subSubject": out.get("sub_subject", ""),
        "module": out.get("module", ""),
        "knowledgePoints": out.get("knowledge_points") or [],
        "stem": out.get("stem") or "",
        "options": out.get("options") or [],
        "userAnswer": out.get("user_answer") or "",
        "correctAnswer": out.get("correct_answer") or "",
        "explanation": out.get("explanation") or {},
        "errorType": out.get("error_type") or "",
        "occurrenceCount": int(out.get("occurrence_count") or 0),
        "practiceCount": int(out.get("practice_count") or 0),
        "correctStreak": int(out.get("correct_streak") or 0),
        "mastered": bool(out.get("mastered")),
        "firstWrongAt": out.get("first_wrong_at") or "",
        "lastWrongAt": out.get("last_wrong_at") or "",
        "lastPracticedAt": out.get("last_practiced_at") or "",
        "note": out.get("note") or "",
    }


def _wrong_upsert(uid: str, paper: dict, item: dict, is_correct: bool, when: str) -> None:
    if not _available():
        return
    qid = item.get("questionId", "")
    if not qid:
        return
    kp = json.dumps(item.get("knowledgePoints") or [], ensure_ascii=False)
    options = json.dumps(item.get("options") or [], ensure_ascii=False)
    explanation = json.dumps(item.get("explanation") or {}, ensure_ascii=False)
    with _connect() as conn:
        with conn.cursor() as cur:
            if not is_correct:
                sql = """
                INSERT INTO wrong_questions
                  (user_id, question_id, paper_id, paper_title, subject, question_type, difficulty,
                   sub_subject, module, knowledge_points, stem, options, user_answer, correct_answer,
                   explanation, error_type, occurrence_count, practice_count, correct_streak, mastered,
                   first_wrong_at, last_wrong_at, last_practiced_at, note)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,1,0,0,%s,%s,%s,'')
                ON DUPLICATE KEY UPDATE
                  paper_id=VALUES(paper_id), paper_title=VALUES(paper_title), difficulty=VALUES(difficulty),
                  question_type=VALUES(question_type), sub_subject=VALUES(sub_subject), module=VALUES(module),
                  knowledge_points=VALUES(knowledge_points), stem=VALUES(stem), options=VALUES(options),
                  user_answer=VALUES(user_answer), correct_answer=VALUES(correct_answer),
                  explanation=VALUES(explanation), error_type=VALUES(error_type),
                  occurrence_count=occurrence_count+1, practice_count=practice_count+1,
                  correct_streak=0, mastered=0, last_wrong_at=VALUES(last_wrong_at),
                  last_practiced_at=VALUES(last_practiced_at)
                """
                cur.execute(sql, (
                    uid, qid, paper.get("paperId", ""), paper.get("paperTitle", ""), paper.get("subject", ""),
                    item.get("type", ""), item.get("difficulty", ""), item.get("subSubject", ""),
                    item.get("module", ""), kp, item.get("stem", ""), options, str(item.get("userAnswer", "")),
                    str(item.get("correctAnswer", "")), explanation, item.get("errorType", ""),
                    when, when, when,
                ))
            else:
                cur.execute(
                    """
                    UPDATE wrong_questions
                    SET mastered=CASE WHEN correct_streak >= 1 THEN 1 ELSE mastered END,
                        correct_streak=correct_streak+1,
                        practice_count=practice_count+1,
                        last_practiced_at=%s,
                        note=note
                    WHERE user_id=%s AND question_id=%s
                    """,
                    (when, uid, qid),
                )


def _wrong_list(uid: str, subject: str | None = None) -> list[dict]:
    if not _available():
        return []
    sql = "SELECT * FROM wrong_questions WHERE user_id=%s"
    params: list[Any] = [uid]
    if subject:
        sql += " AND subject=%s"
        params.append(subject)
    sql += " ORDER BY last_practiced_at DESC"
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return [_wrong_row_out(r) for r in cur.fetchall()]


def _wrong_patch(uid: str, qid: str, *, mastered: bool | None = None, note: str | None = None) -> dict | None:
    if not _available():
        return None
    sets, params = [], []
    if mastered is not None:
        sets.append("mastered=%s")
        params.append(1 if mastered else 0)
        if mastered:
            sets.append("correct_streak=GREATEST(correct_streak, 2)")
    if note is not None:
        sets.append("note=%s")
        params.append(note[:500])
    if not sets:
        return None
    params += [uid, qid]
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(f"UPDATE wrong_questions SET {', '.join(sets)} WHERE user_id=%s AND question_id=%s", tuple(params))
            cur.execute("SELECT * FROM wrong_questions WHERE user_id=%s AND question_id=%s", (uid, qid))
            row = cur.fetchone()
            return _wrong_row_out(row) if row else None


def _wrong_delete(uid: str, qid: str) -> bool:
    if not _available():
        return False
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM wrong_questions WHERE user_id=%s AND question_id=%s", (uid, qid))
            return cur.rowcount > 0


# ------------------------------------------------------------------ async wrappers

async def user_get(uid: str) -> dict | None:
    try:
        return await asyncio.to_thread(_user_get, uid)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 读取用户失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return None


async def user_get_by_student(student_id: str) -> dict | None:
    try:
        return await asyncio.to_thread(_user_get_by_student, student_id)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 按学号查询失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return None


async def user_save(user: dict) -> None:
    try:
        await asyncio.to_thread(_user_save, user)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 保存用户失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0


async def wrong_upsert(uid: str, paper: dict, item: dict, is_correct: bool, when: str) -> None:
    try:
        await asyncio.to_thread(_wrong_upsert, uid, paper, item, is_correct, when)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 写入错题失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0


async def wrong_list(uid: str, subject: str | None = None) -> list[dict]:
    try:
        return await asyncio.to_thread(_wrong_list, uid, subject)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 读取错题失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return []


async def wrong_patch(uid: str, qid: str, *, mastered: bool | None = None, note: str | None = None) -> dict | None:
    try:
        return await asyncio.to_thread(_wrong_patch, uid, qid, mastered=mastered, note=note)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 更新错题失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return None


async def wrong_delete(uid: str, qid: str) -> bool:
    try:
        return await asyncio.to_thread(_wrong_delete, uid, qid)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL 删除错题失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return False
