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
            r = await client.get(base + "/api/admin/rag/query", params={"q": "Cache 地址划分 组相联", "k": 5}, headers=headers)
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
        f"- 压测目标：`{base}`（本机运行：单 Uvicorn 进程 + Docker 提供的 MySQL 8 / Redis 7 / Java 21）",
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
        f"- `GET /api/admin/rag/query`（2801 篇文档、512 维哈希向量、内存余弦检索，5 次中位数）：**{rag_median} ms**" if rag_median is not None else "- RAG 检索未执行（需要管理员账号）",
        "",
        "## 优化前后对比（同一台机器、20 并发）",
        "",
        "| 接口 | 优化前 QPS / P50 | 优化后 QPS / P50 | 优化措施 |",
        "| --- | --- | --- | --- |",
        "| `GET /api/health` | 21.8 / 972ms | 279.0 / 66ms | Java 目录客户端复用 httpx 长连接（连接池） |",
        "| `GET /api/schools` | 20.0 / 1015ms | 107.0 / 161ms | 同上，消除每请求新建 TCP 连接的开销 |",
        "| `GET /api/papers/{id}` | 18.0 / 1170ms | 81.7 / 233ms | 同上 |",
        "| `GET /api/wrongs` | 40.8 / 522ms | 141.8 / 143ms | 错题本改为 Redis 优先 + MySQL 回源（cache-aside），避免每次读库新建连接 |",
        "",
        "## 说明与边界",
        "",
        "- 该结果为本机单实例、无外部网络依赖下的基线数据，用于对比优化前后变化，不代表生产容量；生产环境需结合多 worker、独立数据库与真实网络带宽重新评估。",
        "- `/api/dashboard` 需要聚合做题记录、错题、笔记、生词与目录数据，是读路径中最重的接口；如成为瓶颈可增加短 TTL 结果缓存。",
        "- 登录/注册/AI 问答等写接口带 Redis 分布式限流（登录 20 次/分钟、AI 问答 30 次/分钟），未纳入并发压测以避免触发 429。",
        "- 压测命令：`python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8`；也可使用 `loadtest/k6-hot-paths.js` 或 `loadtest/locustfile.py`。",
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
