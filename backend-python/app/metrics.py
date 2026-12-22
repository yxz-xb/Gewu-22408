# -*- coding: utf-8 -*-
"""轻量可观测性指标：请求计数、路由延迟分位、业务计数器与 Prometheus 文本输出。

- 纯进程内实现，无第三方依赖
- 延迟使用固定容量的环形样本（每个路由保留最近 1000 次），用于估算 P50/P95/P99
- 多 worker 部署时每个进程独立统计，可由 /api/metrics 聚合或接入 Prometheus 抓取
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any

_LOCK = threading.Lock()
_STARTED_AT = time.time()
_COUNTERS: dict[str, float] = defaultdict(float)
_ROUTE_LATENCY: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=1000))
_ROUTE_ERRORS: dict[str, int] = defaultdict(int)
_ROUTE_COUNT: dict[str, int] = defaultdict(int)


def inc(name: str, value: float = 1.0) -> None:
    with _LOCK:
        _COUNTERS[name] += value


def get_counter(name: str) -> float:
    with _LOCK:
        return _COUNTERS.get(name, 0.0)


def observe_request(route: str, status: int, elapsed_ms: float) -> None:
    with _LOCK:
        _ROUTE_COUNT[route] += 1
        _ROUTE_LATENCY[route].append(round(elapsed_ms, 3))
        if status >= 400:
            _ROUTE_ERRORS[route] += 1


def _percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(round((len(sorted_values) - 1) * p))))
    return sorted_values[idx]


def route_stats() -> list[dict]:
    with _LOCK:
        snapshot = [(r, _ROUTE_COUNT[r], _ROUTE_ERRORS[r], list(_ROUTE_LATENCY[r])) for r in _ROUTE_COUNT]
    out = []
    for route, count, errors, samples in snapshot:
        samples.sort()
        out.append({
            "route": route,
            "count": count,
            "errors": errors,
            "errorRate": round(errors / count, 4) if count else 0.0,
            "p50": round(_percentile(samples, 0.50), 1),
            "p95": round(_percentile(samples, 0.95), 1),
            "p99": round(_percentile(samples, 0.99), 1),
            "avg": round(sum(samples) / len(samples), 1) if samples else 0.0,
            "max": round(max(samples), 1) if samples else 0.0,
        })
    out.sort(key=lambda x: x["count"], reverse=True)
    return out


def snapshot() -> dict[str, Any]:
    with _LOCK:
        counters = dict(_COUNTERS)
    return {
        "uptimeSec": round(time.time() - _STARTED_AT, 1),
        "counters": counters,
        "routes": route_stats(),
    }


def prometheus_text() -> str:
    lines: list[str] = []
    snap = snapshot()
    lines.append("# HELP yantu_uptime_seconds Process uptime in seconds")
    lines.append("# TYPE yantu_uptime_seconds gauge")
    lines.append(f"yantu_uptime_seconds {snap['uptimeSec']}")
    for name, value in sorted(snap["counters"].items()):
        metric = "yantu_" + "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in name)
        lines.append(f"# TYPE {metric} counter")
        lines.append(f"{metric} {value:g}")
    lines.append("# HELP yantu_http_request_duration_ms Request latency in milliseconds")
    lines.append("# TYPE yantu_http_request_duration_ms gauge")
    for r in snap["routes"]:
        label = r["route"].replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'yantu_http_request_duration_ms{{route="{label}",quantile="0.5"}} {r["p50"]}')
        lines.append(f'yantu_http_request_duration_ms{{route="{label}",quantile="0.95"}} {r["p95"]}')
        lines.append(f'yantu_http_request_duration_ms{{route="{label}",quantile="0.99"}} {r["p99"]}')
        lines.append(f'yantu_http_requests_total{{route="{label}"}} {r["count"]}')
        lines.append(f'yantu_http_errors_total{{route="{label}"}} {r["errors"]}')
    return "\n".join(lines) + "\n"
