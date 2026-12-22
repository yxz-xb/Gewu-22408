# -*- coding: utf-8 -*-
"""MySQL 降级补偿同步测试：写失败入队、恢复后重放、超限进入死信队列。"""
import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

os.environ.setdefault("REDIS_URL", "memory://")
os.environ.setdefault("FREE_LLM_ENABLED", "false")
os.environ.setdefault("MYSQL_HOST", "")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db, persistence  # noqa: E402
from app.config import settings  # noqa: E402
from app.store import store  # noqa: E402


class OutboxTests(unittest.TestCase):
    def setUp(self):
        asyncio.run(store.delete(persistence.OUTBOX_KEY, persistence.DEAD_KEY))
        persistence._STATS.update({"flushedTotal": 0, "failedTotal": 0, "deadTotal": 0, "lastError": "", "lastFlushAt": ""})

    def tearDown(self):
        asyncio.run(store.delete(persistence.OUTBOX_KEY, persistence.DEAD_KEY))

    def test_failed_write_enqueues_and_flushes_after_recovery(self):
        async def scenario():
            with patch.object(settings, "mysql_enabled", True):
                with patch.object(db, "note_upsert", AsyncMock(return_value=False)):
                    ok = await persistence.persist_note("u1", {"id": "n1", "title": "测试笔记"})
                self.assertFalse(ok)
                self.assertEqual(await persistence.outbox_size(), 1)

                # MySQL 恢复：flush 重放并清空队列
                with patch.object(db, "note_upsert", AsyncMock(return_value=True)) as upsert, \
                        patch.object(db, "mysql_status", return_value={"connected": True}):
                    res = await persistence.flush_outbox()
                self.assertEqual(res["flushed"], 1)
                self.assertEqual(res["pending"], 0)
                upsert.assert_awaited_once()
                self.assertEqual(await persistence.outbox_size(), 0)

        asyncio.run(scenario())

    def test_repeated_failure_moves_to_dead_letter(self):
        async def scenario():
            with patch.object(settings, "mysql_enabled", True), patch.object(settings, "outbox_max_retries", 2):
                with patch.object(db, "vocab_upsert", AsyncMock(return_value=False)):
                    await persistence.persist_vocab("u1", {"word": "quaint", "status": "生疏"})
                self.assertEqual(await persistence.outbox_size(), 1)

                with patch.object(db, "vocab_upsert", AsyncMock(return_value=False)), \
                        patch.object(db, "mysql_status", return_value={"connected": True}):
                    first = await persistence.flush_outbox()
                    self.assertEqual(first["failed"], 1)
                    self.assertEqual(first["dead"], 0)
                    self.assertEqual(await persistence.outbox_size(), 1)

                    second = await persistence.flush_outbox()
                    self.assertEqual(second["dead"], 1)
                    self.assertEqual(second["pending"], 0)
                self.assertEqual(await store.r.llen(persistence.DEAD_KEY), 1)

        asyncio.run(scenario())

    def test_mysql_disabled_keeps_redis_only(self):
        async def scenario():
            with patch.object(settings, "mysql_enabled", False):
                ok = await persistence.persist_note("u1", {"id": "n1"})
            self.assertTrue(ok)
            self.assertEqual(await persistence.outbox_size(), 0)

        asyncio.run(scenario())

    def test_hydrate_notes_reads_mysql_when_redis_empty(self):
        async def scenario():
            with patch.object(settings, "mysql_enabled", True):
                with patch.object(db, "mysql_status", return_value={"connected": True}), \
                        patch.object(db, "notes_list", AsyncMock(return_value=[
                            {"id": "n-db", "userId": "u-h", "title": "回源笔记", "subject": "408",
                             "content": "来自 MySQL", "tags": [], "source": None,
                             "createdAt": "2026-01-01T00:00:00", "updatedAt": "2026-01-01T00:00:00"},
                        ])):
                    await persistence.hydrate_notes("u-h")
            cached = await store.hget_json("u:u-h:notes", "n-db")
            self.assertIsNotNone(cached)
            self.assertEqual(cached["title"], "回源笔记")

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
