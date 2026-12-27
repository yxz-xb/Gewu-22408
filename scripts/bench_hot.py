# -*- coding: utf-8 -*-
"""本地热点接口基准测试：输出 QPS / P50 / P95 / P99 与 Markdown 报告。

用法（需先启动后端并准备好演示账号）：
    python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8 \
        --out docs/loadtest-report.md
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

import httpx

ENDPOINTS = [
    ("GET /api/health", "/api/health", "服务健康检查"),
    ("GET /api/auth/me", "/api/auth/me", "当前用户信息"),
    ("GET /api/dashboard", "/api/dashboard", "学习总览聚合（较重）"),
    ("GET /api/schools", "/api/schools?sort=default", "院校库列表（82 所）"),
    ("GET /api/schools/{id}", "/api/schools/sch-001", "院校详情（含分数线）"),
    ("GET /api/papers", "/api/papers", "试卷列表（71 套）"),
    ("GET /api/papers/{id}", "/api/papers/paper-408-2026", "试卷详情（公开版）"),
    ("GET /api/wrongs", "/api/wrongs", "错题本（MySQL/Redis）"),
    ("GET /api/notes", "/api/notes", "个人笔记"),
    ("GET /api/videos", "/api/videos", "视频精讲列表"),
]


def percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(round((len(sorted_values) - 1) * p))))
    return sorted_values[idx]


async def bench_endpoint(client: httpx.AsyncClient, base: str, name: str, path: str, headers: dict, concurrency: int, duration: float) -> dict:
    latencies: list[float] = []
    errors = 0
    stop_at = time.perf_counter() + duration
    lock = asyncio.Lock()

    async def worker() -> None:
        nonlocal errors
        while time.perf_counter() < stop_at:
            started = time.perf_counter()
            try:
                resp = await client.get(base + path, headers=headers)
                elapsed = (time.perf_counter() - started) * 1000
                async with lock:
                    latencies.append(elapsed)
                    if resp.status_code >= 400:
                        errors += 1
            except Exception:
                async with lock:
                    errors += 1

    workers = [asyncio.create_task(worker()) for _ in range(concurrency)]
    await asyncio.gather(*workers)
    latencies.sort()
    total = len(latencies)
    wall = duration
    return {
        "name": name,
        "path": path,
        "requests": total,
        "errors": errors,
        "qps": round(total / wall, 1),
        "p50": round(percentile(latencies, 0.50), 1),
        "p95": round(percentile(latencies, 0.95), 1),
        "p99": round(percentile(latencies, 0.99), 1),
        "avg": round(statistics.mean(latencies), 1) if latencies else 0.0,
        "max": round(max(latencies), 1) if latencies else 0.0,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--student-id", default="202422408")
    parser.add_argument("--password", default="22408")
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument("--admin-username", default=os.getenv("ADMIN_USERNAME", ""))
    parser.add_argument("--admin-password", default=os.getenv("ADMIN_PASSWORD", ""))
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    base = args.base.rstrip("/")
    timeout = httpx.Timeout(30.0)
    async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_connections=args.concurrency * 2)) as client:
        login = await client.post(base + "/api/auth/login", json={"studentId": args.student_id, "password": args.password})
        if login.status_code != 200:
            login = await client.post(base + "/api/auth/demo")
        login.raise_for_status()
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        admin_headers = headers
        if args.admin_username and args.admin_password:
            admin_login = await client.post(
                base + "/api/auth/login",
                json={"studentId": args.admin_username, "password": args.admin_password},
            )
            if admin_login.status_code == 200:
                admin_headers = {"Authorization": f"Bearer {admin_login.json()['token']}"}
            else:
                print(f"admin login failed: HTTP {admin_login.status_code}，RAG 延迟将跳过")

        # 预热：每个接口先发少量请求，避免 JVM JIT / 连接池冷启动污染结果
        for _, path, _ in ENDPOINTS:
            for _ in range(5):
                try:
                    await client.get(base + path, headers=headers)
                except Exception:
                    pass

        results = []
        for name, path, desc in ENDPOINTS:
            row = await bench_endpoint(client, base, name, path, headers, args.concurrency, args.duration)
            row["desc"] = desc
            results.append(row)
            print(f"{name:28s} qps={row['qps']:7.1f} p50={row['p50']:6.1f}ms p95={row['p95']:6.1f}ms p99={row['p99']:6.1f}ms errors={row['errors']}")

        # RAG 检索单次延迟（5 次取中位数），需管理员权限
        rag_ms: list[float] = []
        for _ in range(5):
            t0 = time.perf_counter()
            r = await client.get(base + "/api/admin/rag/query", params={"q": "Cache 地址划分 组相联", "k": 5}, headers=admin_headers)
            if r.status_code == 200:
                rag_ms.append(round((time.perf_counter() - t0) * 1000, 1))
        rag_median = round(statistics.median(rag_ms), 1) if rag_ms else None

    total_requests = sum(r["requests"] for r in results)
    total_errors = sum(r["errors"] for r in results)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# 热点接口压测报告",
        "",
        f"- 生成时间：{now}",
        f"- 压测目标：`{base}`（本机 Docker Compose 单实例：Java 21 / Spring Boot 3 核心服务 + MySQL 8 + Redis 7 + Python AI 内部服务）",
        f"- 压测方式：每个接口独立压测 {args.duration:g}s，固定并发 {args.concurrency}（`scripts/bench_hot.py`，基于 httpx 异步客户端）",
        f"- 总请求数：{total_requests}，错误数：{total_errors}",
        "",
        "## 结果明细",
        "",
        "| 接口 | 说明 | 请求数 | QPS | P50 (ms) | P95 (ms) | P99 (ms) | 平均 (ms) | 错误 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| `{r['name']}` | {r['desc']} | {r['requests']} | {r['qps']} | {r['p50']} | {r['p95']} | {r['p99']} | {r['avg']} | {r['errors']} |"
        )
    lines += [
        "",
        "## RAG 检索延迟",
        "",
        f"- `GET /api/admin/rag/query`（查询「Cache 地址划分 组相联」，Top-5，5 次中位数）：**{rag_median} ms**" if rag_median is not None else "- RAG 检索未执行（需要管理员账号，可通过 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 环境变量或同名参数提供）",
        "",
        "## 说明与边界",
        "",
        "- 该结果为本机 Docker Compose 单实例（Java 核心服务 + MySQL 8 + Redis 7）的基线数据，不代表生产容量；生产环境需结合多实例、独立数据库与真实网络带宽重新评估。",
        "- 本机为 Windows Docker Desktop 环境，端口转发与同机其他容器会带来额外抖动，QPS 与分位延迟仅用于本地基线对比。",
        "- `/api/dashboard` 需要聚合做题记录、错题、笔记、生词与目录数据，是读路径中最重的接口；如成为瓶颈可增加短 TTL 结果缓存。",
        "- 登录/注册/AI 问答等写接口带 Redis 分布式限流（登录 20 次/分钟、AI 问答 30 次/分钟），未纳入并发压测以避免触发 429。",
        "- RAG 检索质量评测（Hit@5 / MRR / 平均延迟）见 `docs/rag-eval-report.md`。",
        "- 压测命令：`python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8 --out docs/loadtest-report.md`（RAG 延迟需管理员账号，可设置 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 或传入 `--admin-username` / `--admin-password`）；也可使用 `loadtest/k6-hot-paths.js` 或 `loadtest/locustfile.py`。",
        "",
    ]
    report = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"report written: {args.out}")
    else:
        print("\n" + report)


if __name__ == "__main__":
    asyncio.run(main())
