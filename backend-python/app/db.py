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


def _raw_connect(with_db: bool = True, timeout: int = 4):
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


class _PooledConnection:
    """连接池租出的连接代理：with 退出时归还连接而不是真正关闭。"""

    def __init__(self, pool: "_ConnPool", conn: Any):
        self._pool = pool
        self._conn = conn
        self._closed = False

    def __getattr__(self, name: str):
        return getattr(self._conn, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close(broken=exc_type is not None)
        return False

    def close(self, broken: bool = False):
        if self._closed:
            return
        self._closed = True
        self._pool.release(self._conn, broken=broken)


class _ConnPool:
    """无第三方依赖的轻量 MySQL 连接池：取用前 ping 自检，异常连接直接丢弃。"""

    def __init__(self, max_idle: int = 8):
        self._max_idle = max_idle
        self._idle: list[Any] = []
        self._lock = threading.Lock()
        self.stats = {"created": 0, "reused": 0, "discarded": 0}

    def acquire(self, timeout: int = 4) -> _PooledConnection:
        while True:
            with self._lock:
                conn = self._idle.pop() if self._idle else None
            if conn is None:
                break
            try:
                conn.ping(reconnect=False)
                with self._lock:
                    self.stats["reused"] += 1
                return _PooledConnection(self, conn)
            except Exception:
                self._discard(conn)
        raw = _raw_connect(with_db=True, timeout=timeout)
        with self._lock:
            self.stats["created"] += 1
        return _PooledConnection(self, raw)

    def release(self, conn: Any, broken: bool = False) -> None:
        if broken:
            self._discard(conn)
            return
        with self._lock:
            if len(self._idle) < self._max_idle:
                self._idle.append(conn)
                return
        self._discard(conn)

    def _discard(self, conn: Any) -> None:
        try:
            conn.close()
        except Exception:
            pass
        with self._lock:
            self.stats["discarded"] += 1

    def close_all(self) -> None:
        with self._lock:
            idle, self._idle = self._idle, []
        for conn in idle:
            try:
                conn.close()
            except Exception:
                pass

    def stats_snapshot(self) -> dict:
        with self._lock:
            return {"idle": len(self._idle), "maxIdle": self._max_idle, **self.stats}


_POOL = _ConnPool()

# 探测连接超时（秒）：故障时缩短等待，配合快速失败避免拖慢线程池
_PROBE_TIMEOUT = 2


def _connect(with_db: bool = True, timeout: int = 4):
    """获取数据库连接。with_db=True 时从连接池租用（退出 with 自动归还）。"""
    if not with_db:
        return _raw_connect(with_db=False, timeout=timeout)
    return _POOL.acquire(timeout=timeout)


def pool_stats() -> dict:
    return _POOL.stats_snapshot()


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
    ("0003_learning_tables", [
        "ALTER TABLE users ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'user'",
        """
        CREATE TABLE IF NOT EXISTS notes (
          user_id VARCHAR(40) NOT NULL,
          id VARCHAR(64) NOT NULL,
          subject VARCHAR(16) NOT NULL DEFAULT '',
          title VARCHAR(255) NOT NULL DEFAULT '',
          content MEDIUMTEXT,
          tags JSON NULL,
          source JSON NULL,
          created_at VARCHAR(32) NOT NULL DEFAULT '',
          updated_at VARCHAR(32) NOT NULL DEFAULT '',
          PRIMARY KEY (user_id, id),
          INDEX idx_notes_user_updated (user_id, updated_at),
          INDEX idx_notes_user_subject (user_id, subject)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS vocab (
          user_id VARCHAR(40) NOT NULL,
          word VARCHAR(120) NOT NULL,
          status VARCHAR(16) NOT NULL DEFAULT '生疏',
          added_at VARCHAR(32) NOT NULL DEFAULT '',
          last_reviewed_at VARCHAR(32) NOT NULL DEFAULT '',
          data JSON NOT NULL,
          PRIMARY KEY (user_id, word),
          INDEX idx_vocab_user_status (user_id, status),
          INDEX idx_vocab_user_added (user_id, added_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS attempts (
          id VARCHAR(64) NOT NULL PRIMARY KEY,
          user_id VARCHAR(40) NOT NULL,
          paper_id VARCHAR(80) NOT NULL DEFAULT '',
          subject VARCHAR(16) NOT NULL DEFAULT '',
          mode VARCHAR(16) NOT NULL DEFAULT '',
          status VARCHAR(16) NOT NULL DEFAULT '',
          started_at VARCHAR(32) NOT NULL DEFAULT '',
          submitted_at VARCHAR(32) NOT NULL DEFAULT '',
          elapsed_sec INT NOT NULL DEFAULT 0,
          data JSON NOT NULL,
          INDEX idx_attempts_user_submitted (user_id, submitted_at),
          INDEX idx_attempts_user_status (user_id, status),
          INDEX idx_attempts_paper (paper_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS content_overrides (
          kind VARCHAR(16) NOT NULL,
          target_id VARCHAR(160) NOT NULL,
          patch JSON NULL,
          deleted TINYINT(1) NOT NULL DEFAULT 0,
          updated_by VARCHAR(40) NOT NULL DEFAULT '',
          updated_at VARCHAR(32) NOT NULL DEFAULT '',
          PRIMARY KEY (kind, target_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_audit_logs (
          id BIGINT AUTO_INCREMENT PRIMARY KEY,
          actor_id VARCHAR(40) NOT NULL DEFAULT '',
          actor_name VARCHAR(64) NOT NULL DEFAULT '',
          action VARCHAR(64) NOT NULL DEFAULT '',
          target_kind VARCHAR(24) NOT NULL DEFAULT '',
          target_id VARCHAR(160) NOT NULL DEFAULT '',
          detail JSON NULL,
          created_at VARCHAR(32) NOT NULL DEFAULT '',
          INDEX idx_audit_created (created_at),
          INDEX idx_audit_actor (actor_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
    ]),
]


def _ensure_schema(create_db: bool = True):
    try:
        conn = _connect(with_db=True, timeout=_PROBE_TIMEOUT)
    except Exception as exc:  # noqa: BLE001
        if not create_db:
            raise exc
        # 数据库尚未创建：尝试用当前账号创建后重连
        try:
            with _connect(with_db=False, timeout=_PROBE_TIMEOUT) as root_conn:
                with root_conn.cursor() as cur:
                    cur.execute(
                        f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` "
                        "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
            conn = _connect(with_db=True, timeout=_PROBE_TIMEOUT)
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
    """MySQL 可用性探测。

    - 失败后 _RETRY_SECONDS 内直接返回 False（熔断冷却期，快速失败）
    - 探测锁改为非阻塞获取：已有线程在探测时其余请求立即失败，避免大量线程排队等待建连超时
    - 连接异常时清空空闲连接池
    """
    if not settings.mysql_enabled:
        return False
    now = time.time()
    if not force and _state["checked_at"] and now - _state["checked_at"] < _RETRY_SECONDS:
        return bool(_state["ok"] and _state["schema"])
    if not _lock.acquire(blocking=False):
        if not force:
            return False
        _lock.acquire()
    try:
        now = time.time()
        if not force and _state["checked_at"] and now - _state["checked_at"] < _RETRY_SECONDS:
            return bool(_state["ok"] and _state["schema"])
        first_check = not _state["checked_at"]
        try:
            _ensure_schema(create_db=force or first_check)
            _state.update(ok=True, schema=True)
        except Exception as exc:  # noqa: BLE001
            _state.update(ok=False, schema=False)
            _POOL.close_all()
            logger.warning("MySQL 不可用，降级使用 Redis: %s", exc)
        _state["checked_at"] = time.time()
        return bool(_state["ok"] and _state["schema"])
    finally:
        _lock.release()


def mysql_status() -> dict:
    return {
        "enabled": settings.mysql_enabled,
        "connected": bool(_state["ok"]),
        "database": settings.mysql_database if settings.mysql_enabled else "",
        "host": settings.mysql_host if settings.mysql_enabled else "",
        "pool": _POOL.stats_snapshot(),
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
    doc["role"] = row.get("role") or doc.get("role") or "user"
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


def _user_save(user: dict) -> bool:
    if not _available():
        return False
    data = json.dumps(user, ensure_ascii=False)
    sql = """
    INSERT INTO users (id, student_id, name, school, email, password_hash, salt, avatar_color,
                       target_school_id, target_school_name, is_demo, role, data, created_at, updated_at)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      student_id=VALUES(student_id), name=VALUES(name), school=VALUES(school), email=VALUES(email),
      password_hash=VALUES(password_hash), salt=VALUES(salt), avatar_color=VALUES(avatar_color),
      target_school_id=VALUES(target_school_id), target_school_name=VALUES(target_school_name),
      is_demo=VALUES(is_demo), role=VALUES(role), data=VALUES(data), updated_at=VALUES(updated_at)
    """
    params = (
        user.get("id", ""), user.get("studentId", ""), user.get("name", ""), user.get("school", ""),
        user.get("email", ""), user.get("passwordHash", ""), user.get("salt", ""), user.get("avatarColor", "#C9502C"),
        user.get("targetSchoolId", ""), user.get("targetSchoolName", ""), 1 if user.get("isDemo") else 0,
        user.get("role") or "user", data, user.get("createdAt", ""), user.get("updatedAt", ""),
    )
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
    return True


def _user_list(q: str = "", role: str = "", limit: int = 100) -> list[dict]:
    if not _available():
        return []
    sql = ("SELECT id, student_id, name, school, email, role, is_demo, created_at, updated_at, data "
           "FROM users WHERE 1=1")
    params: list[Any] = []
    if q:
        sql += " AND (student_id LIKE %s OR name LIKE %s OR school LIKE %s)"
        like = f"%{q}%"
        params += [like, like, like]
    if role:
        sql += " AND role=%s"
        params.append(role)
    sql += " ORDER BY created_at DESC LIMIT %s"
    params.append(max(1, min(limit, 500)))
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()
    out = []
    for row in rows:
        doc = _decode_user(row) or {}
        out.append({
            "id": row["id"], "studentId": row["student_id"], "name": row["name"], "school": row["school"],
            "email": row.get("email", ""), "role": row.get("role") or "user", "isDemo": bool(row.get("is_demo")),
            "createdAt": row.get("created_at", ""), "updatedAt": row.get("updated_at", ""),
            "stats": {
                "notes": 0, "vocab": 0,
            },
            "data": {k: doc.get(k) for k in ("targetSchoolName", "examYear", "bio") if k in doc},
        })
    return out


def _user_set_role(uid: str, role: str) -> dict | None:
    if not _available():
        return None
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET role=%s WHERE id=%s", (role, uid))
            if cur.rowcount == 0:
                return None
            cur.execute("SELECT * FROM users WHERE id=%s", (uid,))
            return _decode_user(cur.fetchone())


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


def _wrong_upsert(uid: str, paper: dict, item: dict, is_correct: bool, when: str) -> bool:
    if not _available():
        return False
    qid = item.get("questionId", "")
    if not qid:
        return True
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
    return True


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


# ------------------------------------------------------------------ notes

def _note_upsert(uid: str, note: dict) -> bool:
    if not _available():
        return False
    sql = """
    INSERT INTO notes (user_id, id, subject, title, content, tags, source, created_at, updated_at)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      subject=VALUES(subject), title=VALUES(title), content=VALUES(content),
      tags=VALUES(tags), source=VALUES(source), updated_at=VALUES(updated_at)
    """
    params = (
        uid, note.get("id", ""), note.get("subject", ""), note.get("title", ""), note.get("content", ""),
        json.dumps(note.get("tags") or [], ensure_ascii=False),
        json.dumps(note.get("source"), ensure_ascii=False) if note.get("source") is not None else None,
        note.get("createdAt", ""), note.get("updatedAt", ""),
    )
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
    return True


def _note_delete(uid: str, note_id: str) -> bool:
    if not _available():
        return False
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM notes WHERE user_id=%s AND id=%s", (uid, note_id))
    return True


def _notes_list(uid: str) -> list[dict]:
    if not _available():
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM notes WHERE user_id=%s ORDER BY updated_at DESC", (uid,))
            rows = cur.fetchall()
    out = []
    for row in rows:
        tags = row.get("tags")
        source = row.get("source")
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except Exception:
                tags = []
        if isinstance(source, str):
            try:
                source = json.loads(source)
            except Exception:
                source = None
        out.append({
            "id": row["id"], "userId": row["user_id"], "title": row["title"], "subject": row["subject"],
            "content": row.get("content") or "", "tags": tags or [], "source": source,
            "createdAt": row.get("created_at", ""), "updatedAt": row.get("updated_at", ""),
        })
    return out


# ------------------------------------------------------------------ vocab

def _vocab_upsert(uid: str, item: dict) -> bool:
    if not _available():
        return False
    sql = """
    INSERT INTO vocab (user_id, word, status, added_at, last_reviewed_at, data)
    VALUES (%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      status=VALUES(status), added_at=VALUES(added_at), last_reviewed_at=VALUES(last_reviewed_at), data=VALUES(data)
    """
    params = (
        uid, item.get("word", ""), item.get("status", "生疏"), item.get("addedAt", ""),
        item.get("lastReviewedAt") or "", json.dumps(item, ensure_ascii=False),
    )
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
    return True


def _vocab_delete(uid: str, word: str) -> bool:
    if not _available():
        return False
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM vocab WHERE user_id=%s AND word=%s", (uid, word))
    return True


def _vocab_list(uid: str) -> list[dict]:
    if not _available():
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT data FROM vocab WHERE user_id=%s ORDER BY added_at DESC", (uid,))
            rows = cur.fetchall()
    out = []
    for row in rows:
        raw = row.get("data")
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8", "ignore")
        if isinstance(raw, str):
            try:
                out.append(json.loads(raw))
            except Exception:
                continue
        elif isinstance(raw, dict):
            out.append(raw)
    return out


# ------------------------------------------------------------------ attempts

def _attempt_upsert(attempt: dict) -> bool:
    if not _available():
        return False
    sql = """
    INSERT INTO attempts (id, user_id, paper_id, subject, mode, status, started_at, submitted_at, elapsed_sec, data)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      paper_id=VALUES(paper_id), subject=VALUES(subject), mode=VALUES(mode), status=VALUES(status),
      started_at=VALUES(started_at), submitted_at=VALUES(submitted_at), elapsed_sec=VALUES(elapsed_sec), data=VALUES(data)
    """
    params = (
        attempt.get("id", ""), attempt.get("userId", ""), attempt.get("paperId", ""), attempt.get("subject", ""),
        attempt.get("mode", ""), attempt.get("status", ""), attempt.get("startedAt", ""),
        attempt.get("submittedAt") or "", int(attempt.get("elapsedSec") or 0),
        json.dumps(attempt, ensure_ascii=False),
    )
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
    return True


def _attempt_get(uid: str, aid: str) -> dict | None:
    if not _available():
        return None
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT data FROM attempts WHERE id=%s AND user_id=%s", (aid, uid))
            row = cur.fetchone()
    if not row:
        return None
    raw = row.get("data")
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", "ignore")
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return None
    return raw if isinstance(raw, dict) else None


def _attempt_list(uid: str, limit: int = 50) -> list[dict]:
    if not _available():
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT data FROM attempts WHERE user_id=%s ORDER BY started_at DESC LIMIT %s",
                (uid, max(1, min(limit, 500))),
            )
            rows = cur.fetchall()
    out = []
    for row in rows:
        raw = row.get("data")
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8", "ignore")
        if isinstance(raw, str):
            try:
                out.append(json.loads(raw))
            except Exception:
                continue
        elif isinstance(raw, dict):
            out.append(raw)
    return out


# ------------------------------------------------------------------ content overrides

def _override_upsert(kind: str, target_id: str, patch: dict | None, deleted: bool, updated_by: str, updated_at: str) -> bool:
    if not _available():
        return False
    sql = """
    INSERT INTO content_overrides (kind, target_id, patch, deleted, updated_by, updated_at)
    VALUES (%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      patch=VALUES(patch), deleted=VALUES(deleted), updated_by=VALUES(updated_by), updated_at=VALUES(updated_at)
    """
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (
                kind, target_id, json.dumps(patch or {}, ensure_ascii=False), 1 if deleted else 0,
                updated_by, updated_at,
            ))
    return True


def _override_delete(kind: str, target_id: str) -> bool:
    if not _available():
        return False
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM content_overrides WHERE kind=%s AND target_id=%s", (kind, target_id))
    return True


def _override_list(kind: str | None = None) -> list[dict]:
    if not _available():
        return []
    sql = "SELECT * FROM content_overrides"
    params: list[Any] = []
    if kind:
        sql += " WHERE kind=%s"
        params.append(kind)
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()
    out = []
    for row in rows:
        patch = row.get("patch")
        if isinstance(patch, (bytes, bytearray)):
            patch = patch.decode("utf-8", "ignore")
        if isinstance(patch, str):
            try:
                patch = json.loads(patch)
            except Exception:
                patch = {}
        out.append({
            "kind": row["kind"], "targetId": row["target_id"], "patch": patch or {},
            "deleted": bool(row.get("deleted")), "updatedBy": row.get("updated_by", ""),
            "updatedAt": row.get("updated_at", ""),
        })
    return out


# ------------------------------------------------------------------ audit logs

def _audit_add(entry: dict) -> bool:
    if not _available():
        return False
    sql = """
    INSERT INTO admin_audit_logs (actor_id, actor_name, action, target_kind, target_id, detail, created_at)
    VALUES (%s,%s,%s,%s,%s,%s,%s)
    """
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (
                entry.get("actorId", ""), entry.get("actorName", ""), entry.get("action", ""),
                entry.get("targetKind", ""), entry.get("targetId", ""),
                json.dumps(entry.get("detail") or {}, ensure_ascii=False), entry.get("createdAt", ""),
            ))
    return True


def _audit_list(limit: int = 100) -> list[dict]:
    if not _available():
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM admin_audit_logs ORDER BY id DESC LIMIT %s", (max(1, min(limit, 500)),))
            rows = cur.fetchall()
    out = []
    for row in rows:
        detail = row.get("detail")
        if isinstance(detail, (bytes, bytearray)):
            detail = detail.decode("utf-8", "ignore")
        if isinstance(detail, str):
            try:
                detail = json.loads(detail)
            except Exception:
                detail = {}
        out.append({
            "id": row["id"], "actorId": row.get("actor_id", ""), "actorName": row.get("actor_name", ""),
            "action": row.get("action", ""), "targetKind": row.get("target_kind", ""),
            "targetId": row.get("target_id", ""), "detail": detail or {},
            "createdAt": row.get("created_at", ""),
        })
    return out


def _table_counts() -> dict:
    if not _available():
        return {}
    out: dict[str, int] = {}
    with _connect() as conn:
        with conn.cursor() as cur:
            for table in ("users", "wrong_questions", "notes", "vocab", "attempts", "content_overrides", "admin_audit_logs"):
                try:
                    cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
                    row = cur.fetchone()
                    out[table] = int(row["c"]) if row else 0
                except Exception:
                    out[table] = 0
    return out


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


async def _run(label: str, fn, *args, default=None, **kwargs):
    try:
        return await asyncio.to_thread(fn, *args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        print(f"[yantu22408] MySQL {label}失败: {exc}")
        _state["ok"] = False
        _state["checked_at"] = 0.0
        return default


async def user_save(user: dict) -> bool:
    return bool(await _run("保存用户", _user_save, user, default=False))


async def user_list(q: str = "", role: str = "", limit: int = 100) -> list[dict]:
    return await _run("查询用户列表", _user_list, q, role, limit, default=[]) or []


async def user_set_role(uid: str, role: str) -> dict | None:
    return await _run("更新用户角色", _user_set_role, uid, role, default=None)


async def wrong_upsert(uid: str, paper: dict, item: dict, is_correct: bool, when: str) -> bool:
    return bool(await _run("写入错题", _wrong_upsert, uid, paper, item, is_correct, when, default=False))


async def wrong_list(uid: str, subject: str | None = None) -> list[dict]:
    return await _run("读取错题", _wrong_list, uid, subject, default=[]) or []


async def wrong_patch(uid: str, qid: str, *, mastered: bool | None = None, note: str | None = None) -> dict | None:
    return await _run("更新错题", _wrong_patch, uid, qid, mastered=mastered, note=note, default=None)


async def wrong_delete(uid: str, qid: str) -> bool:
    return bool(await _run("删除错题", _wrong_delete, uid, qid, default=False))


async def note_upsert(uid: str, note: dict) -> bool:
    return bool(await _run("保存笔记", _note_upsert, uid, note, default=False))


async def note_delete(uid: str, note_id: str) -> bool:
    return bool(await _run("删除笔记", _note_delete, uid, note_id, default=False))


async def notes_list(uid: str) -> list[dict]:
    return await _run("读取笔记", _notes_list, uid, default=[]) or []


async def vocab_upsert(uid: str, item: dict) -> bool:
    return bool(await _run("保存生词", _vocab_upsert, uid, item, default=False))


async def vocab_delete(uid: str, word: str) -> bool:
    return bool(await _run("删除生词", _vocab_delete, uid, word, default=False))


async def vocab_list(uid: str) -> list[dict]:
    return await _run("读取生词", _vocab_list, uid, default=[]) or []


async def attempt_upsert(attempt: dict) -> bool:
    return bool(await _run("保存做题记录", _attempt_upsert, attempt, default=False))


async def attempt_get(uid: str, aid: str) -> dict | None:
    return await _run("读取做题记录", _attempt_get, uid, aid, default=None)


async def attempt_list(uid: str, limit: int = 50) -> list[dict]:
    return await _run("读取做题记录列表", _attempt_list, uid, limit, default=[]) or []


async def override_upsert(kind: str, target_id: str, patch: dict | None, deleted: bool, updated_by: str, updated_at: str) -> bool:
    return bool(await _run("保存内容覆盖", _override_upsert, kind, target_id, patch, deleted, updated_by, updated_at, default=False))


async def override_delete(kind: str, target_id: str) -> bool:
    return bool(await _run("删除内容覆盖", _override_delete, kind, target_id, default=False))


async def override_list(kind: str | None = None) -> list[dict]:
    return await _run("读取内容覆盖", _override_list, kind, default=[]) or []


async def audit_add(entry: dict) -> bool:
    return bool(await _run("写入审计日志", _audit_add, entry, default=False))


async def audit_list(limit: int = 100) -> list[dict]:
    return await _run("读取审计日志", _audit_list, limit, default=[]) or []


async def table_counts() -> dict:
    return await _run("统计表行数", _table_counts, default={}) or {}
