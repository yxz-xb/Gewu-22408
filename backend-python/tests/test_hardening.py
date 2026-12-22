# -*- coding: utf-8 -*-
"""安全与健壮性单测：补丁类型校验、连接池、可用性快速失败、RAG 线程卸载。"""
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("REDIS_URL", "memory://")
os.environ.setdefault("FREE_LLM_ENABLED", "false")
os.environ.setdefault("MYSQL_HOST", "")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import content_admin, db, rag  # noqa: E402
from app.config import settings  # noqa: E402


class PatchValidationTests(unittest.TestCase):
    def test_school_valid_patch_normalizes_numbers(self):
        p = content_admin.validate_patch("school", {
            "score2026": 380,
            "enrollCount": 95,
            "tier": "冲刺",
            "tags": ["985", "上海"],
            "description": "简介",
            "scoreLines": [{"year": 2026, "score": 380}],
            "singleLine2026": {"politics": 55, "english": 55, "math": 80, "major": 85},
            "isFeatured": True,
            "ratio": "1.5",
        })
        self.assertEqual(p["score2026"], 380)
        self.assertEqual(p["enrollCount"], 95)
        self.assertEqual(p["scoreLines"][0]["score"], 380)
        self.assertEqual(p["singleLine2026"]["major"], 85)

    def test_school_rejects_wrong_types_and_unknown_fields(self):
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"score2026": "380"})  # 字符串分数
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"enrollCount": "95"})  # 字符串人数
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"score2026": 9999})  # 超范围
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"tags": "985"})  # 非数组
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"tags": ["x"] * 13})  # 超数量
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"description": "x" * 2001})  # 超长度
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"isFeatured": "yes"})
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"hack": 1})
        with self.assertRaises(ValueError):
            content_admin.validate_patch("school", {"singleLine2026": {"math": "80"}})

    def test_question_validation(self):
        ok = content_admin.validate_patch("question", {
            "stem": "题干",
            "answer": "AB",
            "difficulty": "中等",
            "type": "multi",
            "score": 2,
            "options": [{"key": "A", "text": "选项 A"}, {"key": "B", "text": "选项 B"}],
            "knowledgePoints": ["栈", "队列"],
            "explanation": {"approach": "思路", "pitfalls": "易错点"},
        })
        self.assertEqual(ok["difficulty"], "中等")
        self.assertEqual(ok["options"][1]["key"], "B")

        bad_cases = [
            {"difficulty": "很难"},
            {"type": "judge"},
            {"answer": {"a": 1}},
            {"options": [{"key": "A"}]},
            {"options": "A,B"},
            {"knowledgePoints": [1, 2]},
            {"explanation": {"approach": 123}},
            {"score": -1},
            {"stem": "x" * 6001},
        ]
        for patch_data in bad_cases:
            with self.subTest(patch=patch_data):
                with self.assertRaises(ValueError):
                    content_admin.validate_patch("question", patch_data)

    def test_video_validation_and_empty_patch(self):
        ok = content_admin.validate_patch("video", {
            "title": "线性表", "instructor": "王道", "difficulty": "基础",
            "durationMin": 30, "rating": 9.7, "tags": ["线性表"], "highlights": ["要点"],
        })
        self.assertEqual(ok["rating"], 9.7)
        with self.assertRaises(ValueError):
            content_admin.validate_patch("video", {"rating": 12})
        with self.assertRaises(ValueError):
            content_admin.validate_patch("video", {"durationMin": "30"})
        with self.assertRaises(ValueError):
            content_admin.validate_patch("video", {"title": "x" * 121})
        with self.assertRaises(ValueError):
            content_admin.validate_patch("video", {})
        # 软删除允许空 patch
        self.assertEqual(content_admin.validate_patch("video", {}, allow_empty=True), {})


class _FakeConn:
    def __init__(self):
        self.pinged = 0
        self.closed = 0
        self.ping_error = False

    def ping(self, reconnect=False):
        self.pinged += 1
        if self.ping_error:
            raise RuntimeError("gone")
        return True

    def close(self):
        self.closed += 1

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


class ConnectionPoolTests(unittest.TestCase):
    def test_reuses_idle_connection_and_discards_broken(self):
        created = []

        def fake_raw_connect(with_db=True, timeout=4):
            conn = _FakeConn()
            created.append(conn)
            return conn

        pool = db._ConnPool(max_idle=2)
        with patch.object(db, "_raw_connect", fake_raw_connect):
            with pool.acquire() as c1:
                raw1 = c1._conn
            self.assertEqual(raw1.closed, 0)  # 归还池中而非关闭
            with pool.acquire() as c2:
                self.assertIs(c2._conn, raw1)
                self.assertGreaterEqual(raw1.pinged, 1)
            raw1.ping_error = True
            with pool.acquire() as c3:
                self.assertIsNot(c3._conn, raw1)  # ping 失败 -> 丢弃重建
            self.assertEqual(raw1.closed, 1)
            # with 内抛异常会丢弃连接
            with self.assertRaises(RuntimeError):
                with pool.acquire() as c4:
                    raw4 = c4._conn
                    raise RuntimeError("boom")
            self.assertEqual(raw4.closed, 1)
        stats = pool.stats_snapshot()
        self.assertGreaterEqual(stats["created"], 2)
        self.assertGreaterEqual(stats["reused"], 1)
        self.assertGreaterEqual(stats["discarded"], 2)

    def test_available_fails_fast_when_probe_in_progress(self):
        old_state = dict(db._state)
        old_enabled = settings.mysql_enabled
        try:
            settings.mysql_enabled = True
            db._state.update({"ok": False, "checked_at": 0.0, "schema": False})
            db._lock.acquire()
            result = {}

            def probe():
                t0 = time.time()
                result["ok"] = db._available()
                result["elapsed"] = time.time() - t0

            th = threading.Thread(target=probe)
            th.start()
            th.join(timeout=2)
            db._lock.release()
            self.assertFalse(result.get("ok"))
            self.assertLess(result.get("elapsed", 1), 0.5)
        finally:
            settings.mysql_enabled = old_enabled
            db._state.clear()
            db._state.update(old_state)

    def test_available_uses_circuit_breaker_cache(self):
        old_state = dict(db._state)
        old_enabled = settings.mysql_enabled
        try:
            settings.mysql_enabled = True
            db._state.update({"ok": False, "checked_at": time.time(), "schema": False})
            with patch.object(db, "_ensure_schema", side_effect=AssertionError("冷却期内不应重新探测")):
                self.assertFalse(db._available())
        finally:
            settings.mysql_enabled = old_enabled
            db._state.clear()
            db._state.update(old_state)


class RagOffloadTests(unittest.TestCase):
    def test_retrieve_runs_ranking_in_worker_thread(self):
        docs = [{
            "id": "doc:1", "type": "knowledge", "title": "栈和队列",
            "text": "栈是 LIFO 队列是 FIFO", "snippet": "栈是 LIFO 队列是 FIFO",
            "url": "/ai", "subject": "408", "vector": rag.embed("栈和队列 栈是 LIFO 队列是 FIFO"),
        }]
        seen_threads = []
        orig_rank = rag._rank

        def spy_rank(*args, **kwargs):
            seen_threads.append(threading.current_thread().name)
            return orig_rank(*args, **kwargs)

        async def scenario():
            with patch.object(rag, "_ensure_index", return_value=docs), patch.object(rag, "_rank", spy_rank):
                return await rag.retrieve("栈和队列的区别", k=1)

        import asyncio
        out = asyncio.run(scenario())
        self.assertTrue(out)
        self.assertTrue(seen_threads)
        self.assertNotEqual(seen_threads[0], threading.main_thread().name)


class ProductionConfigTests(unittest.TestCase):
    def test_production_rejects_weak_or_unsafe_defaults(self):
        from app.config import Settings

        old = dict(os.environ)
        try:
            os.environ.update({
                "APP_ENV": "production",
                "JWT_SECRET": "short",
                "INTERNAL_API_KEY": "short",
                "ADMIN_PASSWORD": "123456",
                "WX_DEV_MODE": "true",
                "WX_APPID": "wx-only-appid",
                "WX_SECRET": "",
                "SEED_DEMO": "true",
                "ALLOW_DEMO_LOGIN": "true",
            })
            s = Settings()
            self.assertTrue(s.is_production)
            problems = "；".join(s.production_problems())
            self.assertIn("JWT_SECRET", problems)
            self.assertIn("INTERNAL_API_KEY", problems)
            self.assertIn("ADMIN_PASSWORD", problems)
            self.assertIn("WX_DEV_MODE", problems)
            self.assertIn("WX_APPID", problems)
            self.assertIn("ALLOW_DEMO_LOGIN", problems)

            os.environ.update({
                "JWT_SECRET": "x" * 48,
                "INTERNAL_API_KEY": "y" * 24,
                "ADMIN_PASSWORD": "StrongPass123!",
                "WX_DEV_MODE": "false",
                "WX_APPID": "",
                "WX_SECRET": "",
                "SEED_DEMO": "false",
                "ALLOW_DEMO_LOGIN": "false",
            })
            self.assertEqual(Settings().production_problems(), [])
        finally:
            os.environ.clear()
            os.environ.update(old)


if __name__ == "__main__":
    unittest.main()
