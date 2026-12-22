# -*- coding: utf-8 -*-
"""Java 核心服务的内部 HTTP 客户端（AI 服务读取内容目录与用户学习上下文）。"""
from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException

from .config import settings


class CatalogClient:
    def __init__(self) -> None:
        self.base = settings.java_base_url.rstrip("/")
        self._client: httpx.AsyncClient | None = None
        self._paper_full: dict[str, dict] = {}
        self._videos: list[dict] | None = None
        self._paper_list: dict | None = None

    def _http(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(15.0, connect=4.0),
                limits=httpx.Limits(max_connections=100, max_keepalive_connections=40),
                headers={"X-Internal-Key": settings.internal_key},
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None

    def invalidate(self) -> None:
        self._paper_full = {}
        self._videos = None
        self._paper_list = None

    async def _request(self, path: str, params: dict | None = None) -> Any:
        url = f"{self.base}{path}"
        try:
            resp = await self._http().get(url, params=params)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail=f"核心业务服务暂不可用（{exc.__class__.__name__}）")
        if resp.status_code == 404:
            try:
                data = resp.json()
                detail = data.get("detail") or data.get("message") or "资源不存在"
            except Exception:
                detail = "资源不存在"
            raise HTTPException(status_code=404, detail=detail)
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail")
            except Exception:
                detail = None
            raise HTTPException(status_code=resp.status_code if resp.status_code < 500 else 502,
                                detail=detail or f"核心业务服务返回错误 {resp.status_code}")
        return resp.json()

    # ---------------------------------------------------------------- content catalog

    async def papers(self) -> dict:
        if self._paper_list is None:
            self._paper_list = await self._request("/api/internal/ai/papers")
        return self._paper_list

    async def paper(self, paper_id: str) -> dict:
        return await self.paper_full(paper_id)

    async def paper_full(self, paper_id: str) -> dict:
        if paper_id not in self._paper_full:
            self._paper_full[paper_id] = await self._request(f"/api/internal/ai/papers/{paper_id}")
        return self._paper_full[paper_id]

    async def videos(self) -> list[dict]:
        if self._videos is None:
            data = await self._request("/api/internal/ai/videos")
            self._videos = data.get("items", [])
        return self._videos

    async def schools(self, **params: Any) -> dict:
        clean = {k: v for k, v in params.items() if v not in (None, "", False)}
        return await self._request("/api/internal/ai/schools", params=clean)

    async def search(self, q: str) -> dict:
        return await self._request("/api/internal/ai/search", params={"q": q})

    # ---------------------------------------------------------------- user context (AI)

    async def context(self, uid: str) -> dict:
        return await self._request(f"/api/internal/ai/context/{uid}")

    async def corpus(self, uid: str) -> dict:
        return await self._request(f"/api/internal/ai/corpus/{uid}")


catalog = CatalogClient()
