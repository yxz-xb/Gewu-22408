# -*- coding: utf-8 -*-
"""LLM 调用观测：调用次数、成功率、降级次数、延迟、Token 用量与最近调用轨迹。

- 纯进程内实现，不引入第三方依赖；多 worker 时由 Prometheus 采集各进程聚合
- Token 优先取上游响应中的 usage；流式或上游未返回时按字符数估算并标记 estimated
- 同时写入 metrics 计数器，供 /api/metrics 与 Prometheus 导出
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any

from . import metrics
from .utils import now_iso

_LOCK = threading.Lock()
_MAX_RECENT = 60

_STATE: dict[str, Any] = {
    "calls": 0,
    "ok": 0,
    "failed": 0,
    "fallbacks": 0,
    "streamCalls": 0,
    "promptTokens": 0,
    "completionTokens": 0,
    "totalTokens": 0,
    "estimatedTokens": 0,
    "latencyMsTotal": 0.0,
    "lastCallAt": "",
    "lastError": "",
    "byProvider": {},
    "byMode": {},
    "recent": deque(maxlen=_MAX_RECENT),
}


def estimate_tokens(text: str) -> int:
    """粗略估算 Token：中文约 1.5 字/Token，英文约 4 字符/Token。"""
    if not text:
        return 0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    other = len(text) - cjk
    return max(1, int(cjk / 1.5 + other / 4.0))


def _usage_tokens(usage: dict | None) -> tuple[int, int, bool]:
    if not isinstance(usage, dict):
        return 0, 0, False
    prompt = usage.get("prompt_tokens", usage.get("input_tokens"))
    completion = usage.get("completion_tokens", usage.get("output_tokens"))
    total = usage.get("total_tokens")
    prompt_i = int(prompt or 0)
    completion_i = int(completion or 0)
    if not prompt_i and not completion_i and total:
        return int(total), 0, False
    return max(0, prompt_i), max(0, completion_i), bool(prompt_i or completion_i)


def _bucket(name: str) -> dict[str, Any]:
    bucket = _STATE[name]
    return bucket


def record_call(
    *,
    provider: str,
    mode: str,
    model: str = "",
    stream: bool = False,
    ok: bool = True,
    latency_ms: float = 0.0,
    usage: dict | None = None,
    prompt_text: str = "",
    completion_text: str = "",
    fallback: bool = False,
    error: str = "",
    prompt_version: str = "",
    estimated: bool = False,
) -> dict:
    """记录一次 LLM 调用（或本地降级），返回本次记录的摘要。"""
    provider = (provider or "unknown")[:80]
    mode = (mode or "unknown")[:32]
    prompt_tokens, completion_tokens, has_usage = _usage_tokens(usage)
    est = estimated
    if not has_usage:
        est = True
        if not prompt_tokens:
            prompt_tokens = estimate_tokens(prompt_text)
        if not completion_tokens and completion_text:
            completion_tokens = estimate_tokens(completion_text)
    total_tokens = prompt_tokens + completion_tokens
    latency = round(max(0.0, float(latency_ms or 0.0)), 1)
    ts = now_iso()

    with _LOCK:
        _STATE["calls"] += 1
        _STATE["ok" if ok else "failed"] += 1
        if fallback:
            _STATE["fallbacks"] += 1
        if stream:
            _STATE["streamCalls"] += 1
        _STATE["promptTokens"] += prompt_tokens
        _STATE["completionTokens"] += completion_tokens
        _STATE["totalTokens"] += total_tokens
        if est:
            _STATE["estimatedTokens"] += total_tokens
        _STATE["latencyMsTotal"] += latency
        _STATE["lastCallAt"] = ts
        if error:
            _STATE["lastError"] = f"{provider}: {error}"[:300]
        for key, label in (("byProvider", provider), ("byMode", mode)):
            bucket = _STATE[key].setdefault(label, {
                "calls": 0, "ok": 0, "failed": 0, "fallbacks": 0,
                "latencyMsTotal": 0.0, "lastLatencyMs": 0.0,
                "promptTokens": 0, "completionTokens": 0, "totalTokens": 0,
                "lastCallAt": "",
            })
            bucket["calls"] += 1
            bucket["ok" if ok else "failed"] += 1
            if fallback:
                bucket["fallbacks"] += 1
            bucket["latencyMsTotal"] += latency
            bucket["lastLatencyMs"] = latency
            bucket["promptTokens"] += prompt_tokens
            bucket["completionTokens"] += completion_tokens
            bucket["totalTokens"] += total_tokens
            bucket["lastCallAt"] = ts
        item = {
            "ts": ts, "provider": provider, "mode": mode, "model": model,
            "stream": bool(stream), "ok": bool(ok), "fallback": bool(fallback),
            "latencyMs": latency, "promptTokens": prompt_tokens,
            "completionTokens": completion_tokens, "totalTokens": total_tokens,
            "estimated": bool(est), "error": (error or "")[:160],
            "promptVersion": prompt_version,
        }
        _STATE["recent"].append(item)

    metrics.inc("llm_calls_total")
    metrics.inc("llm_tokens_total", total_tokens)
    metrics.inc("llm_latency_ms_total", latency)
    if not ok:
        metrics.inc("llm_errors_total")
    if fallback:
        metrics.inc("llm_fallback_total")
    return item


def _with_avg(bucket: dict[str, Any]) -> dict[str, Any]:
    out = dict(bucket)
    calls = out.get("calls") or 0
    out["avgLatencyMs"] = round(out.get("latencyMsTotal", 0.0) / calls, 1) if calls else 0.0
    out["successRate"] = round(out.get("ok", 0) / calls, 4) if calls else 0.0
    return out


def snapshot(recent_limit: int = 20) -> dict[str, Any]:
    with _LOCK:
        calls = _STATE["calls"]
        recent = list(_STATE["recent"])[-max(1, recent_limit):]
        recent.reverse()
        return {
            "calls": calls,
            "ok": _STATE["ok"],
            "failed": _STATE["failed"],
            "fallbacks": _STATE["fallbacks"],
            "streamCalls": _STATE["streamCalls"],
            "successRate": round(_STATE["ok"] / calls, 4) if calls else 0.0,
            "avgLatencyMs": round(_STATE["latencyMsTotal"] / calls, 1) if calls else 0.0,
            "tokens": {
                "prompt": _STATE["promptTokens"],
                "completion": _STATE["completionTokens"],
                "total": _STATE["totalTokens"],
                "estimated": _STATE["estimatedTokens"],
            },
            "lastCallAt": _STATE["lastCallAt"],
            "lastError": _STATE["lastError"],
            "byProvider": {k: _with_avg(v) for k, v in _STATE["byProvider"].items()},
            "byMode": {k: _with_avg(v) for k, v in _STATE["byMode"].items()},
            "recent": recent,
        }


def reset() -> None:
    """仅测试使用：清空观测统计。"""
    with _LOCK:
        _STATE.update({
            "calls": 0, "ok": 0, "failed": 0, "fallbacks": 0, "streamCalls": 0,
            "promptTokens": 0, "completionTokens": 0, "totalTokens": 0, "estimatedTokens": 0,
            "latencyMsTotal": 0.0, "lastCallAt": "", "lastError": "",
            "byProvider": {}, "byMode": {}, "recent": deque(maxlen=_MAX_RECENT),
        })
