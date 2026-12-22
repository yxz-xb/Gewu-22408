# -*- coding: utf-8 -*-
"""Redis 数据访问层。

所有个人学习数据（个人信息、做题记录、错题、笔记、生词本、进度、AI 会话）均通过本层写入 Redis。
设置 REDIS_URL=memory:// 时使用 fakeredis 的进程内兼容实现，便于本地快速预览与测试。
"""
import json
from typing import Any

import redis.asyncio as aioredis

from .config import settings


class Store:
    def __init__(self, url: str) -> None:
        self.url = url
        self.is_memory = url.startswith("memory://")
        if self.is_memory:
            import fakeredis.aioredis as fake_aioredis

            self.r = fake_aioredis.FakeRedis(decode_responses=True)
        else:
            self.r = aioredis.from_url(url, decode_responses=True, encoding="utf-8")

    async def ping(self) -> bool:
        try:
            return bool(await self.r.ping())
        except Exception:
            return False

    async def close(self) -> None:
        try:
            await self.r.aclose()
        except Exception:
            pass

    # ---------------- JSON helpers ----------------

    async def get_json(self, key: str, default: Any = None) -> Any:
        raw = await self.r.get(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    async def set_json(self, key: str, value: Any, ex: int | None = None) -> None:
        raw = json.dumps(value, ensure_ascii=False)
        if ex:
            await self.r.set(key, raw, ex=ex)
        else:
            await self.r.set(key, raw)

    async def hget_json(self, key: str, field: str, default: Any = None) -> Any:
        raw = await self.r.hget(key, field)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    async def hset_json(self, key: str, field: str, value: Any) -> None:
        await self.r.hset(key, field, json.dumps(value, ensure_ascii=False))

    async def hgetall_json(self, key: str) -> dict[str, Any]:
        raw = await self.r.hgetall(key)
        out: dict[str, Any] = {}
        for k, v in raw.items():
            try:
                out[k] = json.loads(v)
            except Exception:
                out[k] = v
        return out

    async def delete(self, *keys: str) -> None:
        if keys:
            await self.r.delete(*keys)

    async def lrange_json(self, key: str, start: int = 0, end: int = -1) -> list[Any]:
        raw = await self.r.lrange(key, start, end)
        out: list[Any] = []
        for item in raw:
            try:
                out.append(json.loads(item))
            except Exception:
                pass
        return out


store = Store(settings.redis_url)
