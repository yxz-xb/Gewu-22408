# -*- coding: utf-8 -*-
"""Java 内容目录服务的 HTTP 客户端（带轻量内存缓存）。"""
from typing import Any

import httpx
from fastapi import HTTPException

from .config import settings


class CatalogClient:
    def __init__(self) -> None:
        self.base = settings.java_base_url
        self._taxonomy: dict | None = None
        self._routes: dict | None = None
        self._videos: list[dict] | None = None
        self._video_map: dict[str, dict] | None = None
        self._paper_full: dict[str, dict] = {}
        self._paper_list: dict | None = None
        self._course_meta: list[dict] | None = None

    async def _request(self, path: str, params: dict | None = None, *, internal: bool = False) -> Any:
        headers = {"X-Internal-Key": settings.internal_key} if internal else {}
        url = f"{self.base}{path}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail=f"内容服务暂不可用，请确认 Java 目录服务已启动（{exc.__class__.__name__}）")
        if resp.status_code == 404:
            try:
                detail = resp.json().get("message") or resp.json().get("error") or "资源不存在"
            except Exception:
                detail = "资源不存在"
            raise HTTPException(status_code=404, detail=detail)
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"内容服务返回错误 {resp.status_code}")
        return resp.json()

    async def health(self) -> dict:
        return await self._request("/api/health")

    async def taxonomy(self) -> dict:
        if self._taxonomy is None:
            self._taxonomy = await self._request("/api/taxonomy")
        return self._taxonomy

    async def schools(self, **params: Any) -> dict:
        clean = {k: v for k, v in params.items() if v not in (None, "", False)}
        return await self._request("/api/schools", params=clean)

    async def school(self, school_id: str) -> dict:
        return await self._request(f"/api/schools/{school_id}")

    async def routes(self) -> dict:
        if self._routes is None:
            self._routes = await self._request("/api/routes")
        return self._routes

    async def route(self, track_id: str) -> dict:
        return await self._request(f"/api/routes/{track_id}")

    async def videos(self) -> list[dict]:
        if self._videos is None:
            data = await self._request("/api/videos")
            self._videos = data.get("items", [])
        return self._videos

    async def courses_meta(self) -> list[dict]:
        if self._course_meta is None:
            data = await self._request("/api/videos")
            self._course_meta = data.get("courses", [])
        return self._course_meta

    async def video(self, video_id: str) -> dict:
        return await self._request(f"/api/videos/{video_id}")

    async def video_full(self, video_id: str) -> dict:
        if self._video_map is None:
            await self.videos()
            full_list = []
            for v in self._videos or []:
                full = await self._request(f"/api/videos/{v['id']}/full", internal=True)
                full_list.append(full)
            self._video_map = {v["id"]: v for v in full_list}
        if video_id not in self._video_map:
            raise HTTPException(status_code=404, detail="视频不存在")
        return self._video_map[video_id]

    async def video_titles(self) -> dict[str, str]:
        return {v["id"]: v["title"] for v in await self.videos()}

    async def papers(self, **params: Any) -> dict:
        clean = {k: v for k, v in params.items() if v not in (None, "")}
        if not clean:
            if self._paper_list is None:
                self._paper_list = await self._request("/api/papers")
            return self._paper_list
        return await self._request("/api/papers", params=clean)

    async def paper(self, paper_id: str) -> dict:
        return await self._request(f"/api/papers/{paper_id}")

    async def paper_full(self, paper_id: str) -> dict:
        if paper_id not in self._paper_full:
            self._paper_full[paper_id] = await self._request(f"/api/papers/{paper_id}/full", internal=True)
        return self._paper_full[paper_id]

    async def glossary(self, word: str) -> dict:
        return await self._request("/api/glossary", params={"word": word})

    async def search(self, q: str) -> dict:
        return await self._request("/api/search", params={"q": q})


catalog = CatalogClient()
