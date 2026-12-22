# -*- coding: utf-8 -*-
"""真实 MySQL 集成测试：迁移、各业务表读写、连接池复用与 outbox 重放。

默认跳过；设置 MYSQL_HOST（以及 MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE）
后运行，CI 的 python-mysql job 会启动 MySQL 8 服务执行本文件。
"""
import asyncio
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

os.environ.setdefault("REDIS_URL", "memory://")
os.environ.setdefault("FREE_LLM_ENABLED", "false")

MYSQL_HOST = os.getenv("MYSQL_HOST", "").strip()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@unittest.skipUnless(MYSQL_HOST, "未配置 MYSQL_HOST，跳过真实 MySQL 集成测试")
class MySqlIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import db, persistence
        from app.config import settings
        from app.store import store

        cls.db = db
        cls.persistence = persistence
        cls.settings = settings
        cls.store = store

        settings.mysql_host = MYSQL_HOST
        settings.mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
        settings.mysql_user = os.getenv("MYSQL_USER", "root")
        settings.mysql_password = os.getenv("MYSQL_PASSWORD", "")
        settings.mysql_database = os.getenv("MYSQL_DATABASE", "yantu22408")
        settings.mysql_enabled = True
        db._state.update({"ok": False, "checked_at": 0.0, "schema": False})
        if not db.ensure_schema_sync():
            raise RuntimeError(
                f"无法连接 MySQL {MYSQL_HOST}:{settings.mysql_port}/{settings.mysql_database}，请检查 MYSQL_* 环境变量"
            )
        cls.uid = f"u_it_{uuid.uuid4().hex[:12]}"
        cls.student_id = f"IT{uuid.uuid4().hex[:10]}"

    @classmethod
    def tearDownClass(cls):
        db = cls.db
        try:
            with db._connect() as conn:
                with conn.cursor() as cur:
                    for sql in (
                        "DELETE FROM notes WHERE user_id=%s",
                        "DELETE FROM vocab WHERE user_id=%s",
                        "DELETE FROM attempts WHERE user_id=%s",
                        "DELETE FROM wrong_questions WHERE user_id=%s",
                        "DELETE FROM users WHERE id=%s",
                        "DELETE FROM content_overrides WHERE target_id=%s",
                        "DELETE FROM admin_audit_logs WHERE actor_id=%s",
                    ):
                        cur.execute(sql, (cls.uid,))
        finally:
            db._POOL.close_all()
            db._state.update({"ok": False, "checked_at": 0.0, "schema": False})

    def test_01_schema_migrations_applied(self):
        db = self.db
        self.assertTrue(db._available())
        with db._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version FROM schema_migrations")
                versions = {row["version"] for row in cur.fetchall()}
                cur.execute("SHOW TABLES")
                tables = {list(row.values())[0] for row in cur.fetchall()}
        self.assertTrue({"0001_init", "0002_wrong_indexes", "0003_learning_tables"} <= versions)
        self.assertTrue(
            {"users", "wrong_questions", "notes", "vocab", "attempts", "content_overrides", "admin_audit_logs"} <= tables
        )

    def test_02_user_roundtrip_and_role_update(self):
        db = self.db
        user = {
            "id": self.uid, "studentId": self.student_id, "name": "集成测试用户", "school": "测试大学",
            "email": "it@example.com", "passwordHash": "hash", "salt": "salt", "avatarColor": "#123456",
            "targetSchoolId": "sch-001", "targetSchoolName": "测试大学", "isDemo": False, "role": "user",
            "createdAt": "2026-01-01T00:00:00", "updatedAt": "2026-01-01T00:00:00",
        }
        self.assertTrue(asyncio.run(db.user_save(user)))
        got = asyncio.run(db.user_get(self.uid))
        self.assertIsNotNone(got)
        self.assertEqual(got["studentId"], self.student_id)
        self.assertEqual(got["role"], "user")
        self.assertEqual(got["targetSchoolName"], "测试大学")

        by_student = asyncio.run(db.user_get_by_student(self.student_id))
        self.assertIsNotNone(by_student)
        self.assertEqual(by_student["id"], self.uid)

        updated = asyncio.run(db.user_set_role(self.uid, "admin"))
        self.assertEqual(updated["role"], "admin")
        self.assertEqual(asyncio.run(db.user_get(self.uid))["role"], "admin")

        listed = asyncio.run(db.user_list(q=self.student_id))
        self.assertTrue(any(u["id"] == self.uid for u in listed))

    def test_03_learning_records_roundtrip(self):
        db = self.db
        uid = self.uid

        # 笔记：插入、更新、查询、删除
        note = {
            "id": "n-it-1", "subject": "408", "title": "初始标题", "content": "内容",
            "tags": ["栈", "队列"], "source": {"type": "paper"}, "createdAt": "2026-01-01T00:00:00",
            "updatedAt": "2026-01-01T00:00:00",
        }
        self.assertTrue(asyncio.run(db.note_upsert(uid, note)))
        note.update({"title": "更新标题", "updatedAt": "2026-01-02T00:00:00"})
        self.assertTrue(asyncio.run(db.note_upsert(uid, note)))
        notes = asyncio.run(db.notes_list(uid))
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["title"], "更新标题")
        self.assertEqual(notes[0]["tags"], ["栈", "队列"])
        self.assertTrue(asyncio.run(db.note_delete(uid, "n-it-1")))
        self.assertEqual(asyncio.run(db.notes_list(uid)), [])

        # 生词本
        vocab = {"word": "quaint", "status": "生疏", "addedAt": "2026-01-01T00:00:00"}
        self.assertTrue(asyncio.run(db.vocab_upsert(uid, vocab)))
        vocab_list = asyncio.run(db.vocab_list(uid))
        self.assertEqual(vocab_list[0]["word"], "quaint")
        self.assertTrue(asyncio.run(db.vocab_delete(uid, "quaint")))
        self.assertEqual(asyncio.run(db.vocab_list(uid)), [])

        # 错题：答错入库 -> 更新掌握度/笔记 -> 答对累计 -> 删除
        paper = {"paperId": "paper-test", "paperTitle": "测试卷", "subject": "408"}
        item = {
            "questionId": "q-it-1", "type": "single", "difficulty": "基础", "subSubject": "数据结构",
            "module": "栈", "knowledgePoints": ["栈"], "stem": "栈的特点？",
            "options": [{"key": "A", "text": "FIFO"}, {"key": "B", "text": "LIFO"}],
            "userAnswer": "A", "correctAnswer": "B", "explanation": {"approach": "LIFO"}, "errorType": "概念",
        }
        self.assertTrue(asyncio.run(db.wrong_upsert(uid, paper, item, False, "2026-01-01T00:00:00")))
        wrongs = asyncio.run(db.wrong_list(uid))
        self.assertEqual(len(wrongs), 1)
        self.assertEqual(wrongs[0]["questionId"], "q-it-1")
        self.assertEqual(wrongs[0]["knowledgePoints"], ["栈"])
        patched = asyncio.run(db.wrong_patch(uid, "q-it-1", mastered=True, note="记住 LIFO"))
        self.assertTrue(patched["mastered"])
        self.assertEqual(patched["note"], "记住 LIFO")
        self.assertTrue(asyncio.run(db.wrong_upsert(uid, paper, item, True, "2026-01-02T00:00:00")))
        wrongs = asyncio.run(db.wrong_list(uid))
        self.assertGreaterEqual(wrongs[0]["correctStreak"], 1)
        self.assertTrue(asyncio.run(db.wrong_delete(uid, "q-it-1")))
        self.assertEqual(asyncio.run(db.wrong_list(uid)), [])

        # 做题记录
        attempt = {
            "id": f"att-{uuid.uuid4().hex[:10]}", "userId": uid, "paperId": "paper-test", "subject": "408",
            "mode": "single", "status": "submitted", "startedAt": "2026-01-01T00:00:00",
            "submittedAt": "2026-01-01T00:10:00", "elapsedSec": 600,
        }
        self.assertTrue(asyncio.run(db.attempt_upsert(attempt)))
        got = asyncio.run(db.attempt_get(uid, attempt["id"]))
        self.assertEqual(got["paperId"], "paper-test")
        listed = asyncio.run(db.attempt_list(uid))
        self.assertTrue(any(a["id"] == attempt["id"] for a in listed))

        # 内容覆盖层
        self.assertTrue(asyncio.run(db.override_upsert("school", f"sch-{uid}", {"score2026": 380}, False, "admin-1", "2026-01-01T00:00:00")))
        overrides = asyncio.run(db.override_list("school"))
        mine = [o for o in overrides if o["targetId"] == f"sch-{uid}"]
        self.assertEqual(mine[0]["patch"], {"score2026": 380})
        self.assertFalse(mine[0]["deleted"])
        self.assertTrue(asyncio.run(db.override_delete("school", f"sch-{uid}")))
        self.assertFalse(any(o["targetId"] == f"sch-{uid}" for o in asyncio.run(db.override_list("school"))))

        # 审计日志
        self.assertTrue(asyncio.run(db.audit_add({
            "actorId": uid, "actorName": "测试管理员", "action": "it.test",
            "targetKind": "note", "targetId": "n-it-1", "detail": {"score": 1}, "createdAt": "2026-01-01T00:00:00",
        })))
        logs = asyncio.run(db.audit_list(20))
        self.assertTrue(any(l["actorId"] == uid and l["action"] == "it.test" for l in logs))

        counts = asyncio.run(db.table_counts())
        for table in ("users", "wrong_questions", "notes", "vocab", "attempts", "content_overrides", "admin_audit_logs"):
            self.assertIn(table, counts)

    def test_04_connection_pool_reuses_connections(self):
        db = self.db
        before = db.pool_stats()
        for _ in range(4):
            asyncio.run(db.notes_list(self.uid))
            asyncio.run(db.vocab_list(self.uid))
        after = db.pool_stats()
        self.assertGreaterEqual(after["reused"], before["reused"] + 1)
        self.assertGreater(after["idle"], 0)
        self.assertLessEqual(after["idle"], after["maxIdle"])
        status = db.mysql_status()
        self.assertTrue(status["connected"])
        self.assertIn("pool", status)

    def test_05_outbox_replays_into_real_mysql(self):
        db = self.db
        persistence = self.persistence
        uid = self.uid
        note = {
            "id": "n-it-outbox", "subject": "408", "title": "补偿队列重放", "content": "MySQL 恢复后写入",
            "tags": ["outbox"], "source": None, "createdAt": "2026-01-03T00:00:00", "updatedAt": "2026-01-03T00:00:00",
        }

        async def scenario():
            await self.store.delete(persistence.OUTBOX_KEY, persistence.DEAD_KEY)
            with patch.object(db, "note_upsert", AsyncMock(return_value=False)):
                ok = await persistence.persist_note(uid, note)
            self.assertFalse(ok)
            self.assertEqual(await persistence.outbox_size(), 1)

            res = await persistence.flush_outbox()
            self.assertEqual(res["flushed"], 1)
            self.assertEqual(res["pending"], 0)
            self.assertEqual(await persistence.outbox_size(), 0)
            rows = await db.notes_list(uid)
            replayed = [r for r in rows if r["id"] == "n-it-outbox"]
            self.assertEqual(len(replayed), 1)
            self.assertEqual(replayed[0]["title"], "补偿队列重放")
            await self.store.delete(persistence.OUTBOX_KEY, persistence.DEAD_KEY)

        asyncio.run(scenario())
        self.assertTrue(asyncio.run(db.note_delete(uid, "n-it-outbox")))


if __name__ == "__main__":
    unittest.main()
