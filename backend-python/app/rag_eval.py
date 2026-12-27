# -*- coding: utf-8 -*-
"""RAG 检索质量评测：Hit@k、MRR 与平均检索延迟。

- 离线/CI 单元测试：传入构造好的文档列表与用例，走 `rag.rank_docs` 同步评测
- 线上回归：`python -m app.rag_eval [--k 5] [--out docs/rag-eval-report.md]`
  需要 Java 内容服务可用（或已配置 JAVA_BASE_URL）
- 命中判定：返回结果的类型属于 expectTypes 且标题/摘要包含任一 keyword
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from typing import Any, Callable

DEFAULT_CASES: list[dict[str, Any]] = [
    {"query": "PV 操作 信号量 同步 互斥", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["PV", "信号量"]},
    {"query": "虚拟内存 页面置换 LRU", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["虚拟内存", "页面置换", "LRU", "缺页"]},
    {"query": "Cache 地址映射 直接映射 组相联", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["Cache", "映射", "地址"]},
    {"query": "TCP 拥塞控制 慢开始 快重传", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["TCP", "拥塞"]},
    {"query": "二叉树遍历 前序 中序 还原", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["二叉树", "遍历"]},
    {"query": "排序算法 时间复杂度 稳定性", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["排序", "稳定性", "复杂度"]},
    {"query": "中值定理 罗尔 拉格朗日 辅助函数", "subject": "math", "expectTypes": ["knowledge", "video", "question"], "keywords": ["中值定理", "辅助函数"]},
    {"query": "英语阅读 主旨题 干扰项", "subject": "english", "expectTypes": ["knowledge", "video", "question"], "keywords": ["阅读", "主旨", "干扰"]},
    {"query": "栈和队列的区别", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["栈", "队列"]},
    {"query": "数据库索引 B+ 树", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["索引", "B+"]},
    {"query": "指令流水线 数据冒险 控制冒险 转发", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["流水线", "冒险"]},
    {"query": "子网划分 CIDR 子网掩码 主机数", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["子网", "CIDR", "掩码"]},
    {"query": "图的最短路径 Dijkstra 拓扑排序", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["最短路径", "拓扑排序", "Dijkstra"]},
    {"query": "进程和线程的区别 地址空间 调度", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["进程", "线程"]},
    {"query": "TCP 三次握手 四次挥手 TIME_WAIT", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["三次握手", "四次挥手", "TIME_WAIT"]},
    {"query": "死锁 银行家算法 安全序列 资源分配", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["死锁", "银行家", "安全序列"]},
    {"query": "Redis 缓存穿透 击穿 雪崩 持久化", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["Redis", "缓存", "穿透"]},
    {"query": "Cache 写回 写直达 脏位 标记位", "subject": "408", "expectTypes": ["knowledge", "video", "question"], "keywords": ["Cache", "写回", "映射"]},
    {"query": "极限计算 等价无穷小 洛必达 泰勒", "subject": "math", "expectTypes": ["knowledge", "video", "question"], "keywords": ["极限", "等价无穷小", "泰勒"]},
    {"query": "极限计算常用方法 夹逼 单调有界 等价代换", "subject": "math", "expectTypes": ["knowledge", "video", "question"], "keywords": ["极限", "夹逼", "泰勒"]},
    {"query": "特征值 相似对角化 实对称矩阵", "subject": "math", "expectTypes": ["knowledge", "video", "question"], "keywords": ["特征值", "对角化", "实对称"]},
    {"query": "二重积分 交换积分次序 极坐标", "subject": "math", "expectTypes": ["knowledge", "video", "question"], "keywords": ["二重积分", "积分次序", "极坐标"]},
    {"query": "长难句 找主干 切从句 非谓语", "subject": "english", "expectTypes": ["knowledge", "video", "question"], "keywords": ["长难句", "主干", "从句"]},
    {"query": "英语小作文 三段式 建议信 功能句", "subject": "english", "expectTypes": ["knowledge", "video", "question"], "keywords": ["小作文", "三段式", "建议信"]},
    {"query": "英语阅读 细节题 同义替换 干扰项", "subject": "english", "expectTypes": ["knowledge", "video", "question"], "keywords": ["阅读", "细节", "同义替换"]},
    {"query": "矛盾普遍性 特殊性 具体问题具体分析", "subject": "politics", "expectTypes": ["knowledge", "video", "question"], "keywords": ["矛盾", "普遍性", "特殊性"]},
    {"query": "剩余价值 资本有机构成 可变资本", "subject": "politics", "expectTypes": ["knowledge", "video", "question"], "keywords": ["剩余价值", "有机构成"]},
    {"query": "新质生产力 中国式现代化 高质量发展", "subject": "politics", "expectTypes": ["knowledge", "video", "question"], "keywords": ["新质生产力", "中国式现代化"]},
    {"query": "史纲 1840 1949 时间轴 遵义会议", "subject": "politics", "expectTypes": ["knowledge", "video", "question"], "keywords": ["史纲", "1840", "时间轴", "遵义会议"]},
    {"query": "量变 质变 内因 外因 辩证法", "subject": "politics", "expectTypes": ["knowledge", "video", "question"], "keywords": ["量变", "质变", "矛盾"]},
]


def _matches(item: dict, case: dict) -> bool:
    expect_types = case.get("expectTypes")
    if expect_types and item.get("type") not in expect_types:
        return False
    keywords = case.get("keywords") or []
    if not keywords:
        return True
    haystack = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
    return any(str(k).lower() in haystack for k in keywords)


async def evaluate(
    cases: list[dict] | None = None,
    k: int = 5,
    retrieve_fn: Callable[[str], Any] | None = None,
    min_hit_rate: float = 0.6,
) -> dict[str, Any]:
    """执行评测并返回汇总与逐条明细。"""
    from . import rag

    cases = cases or DEFAULT_CASES
    if retrieve_fn is None:
        def retrieve_fn(query: str):
            return rag.retrieve(query, k=k)

    rows: list[dict[str, Any]] = []
    hit_count = 0
    rr_total = 0.0
    latency_total = 0.0
    for case in cases:
        started = time.perf_counter()
        result = retrieve_fn(case["query"])
        if asyncio.iscoroutine(result):
            result = await result
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        items = list(result or [])[:k]
        rank = next((i + 1 for i, item in enumerate(items) if _matches(item, case)), None)
        hit = rank is not None
        if hit:
            hit_count += 1
            rr_total += 1.0 / rank
        latency_total += elapsed_ms
        rows.append({
            "query": case["query"],
            "subject": case.get("subject", ""),
            "hit": hit,
            "rank": rank,
            "latencyMs": elapsed_ms,
            "topType": items[0].get("type", "") if items else "",
            "topTitle": items[0].get("title", "") if items else "",
            "returned": len(items),
        })
    total = len(cases)
    hit_rate = round(hit_count / total, 4) if total else 0.0
    return {
        "k": k,
        "total": total,
        "hits": hit_count,
        "hitRate": hit_rate,
        "mrr": round(rr_total / total, 4) if total else 0.0,
        "avgLatencyMs": round(latency_total / total, 1) if total else 0.0,
        "minHitRate": min_hit_rate,
        "passed": hit_rate >= min_hit_rate,
        "rows": rows,
    }


def evaluate_with_docs(cases: list[dict], docs: list[dict], k: int = 5, min_hit_rate: float = 0.6) -> dict[str, Any]:
    """对给定文档集合做离线同步评测（单元测试与本地调参用）。"""
    from . import rag

    def retrieve_fn(query: str):
        case = next((c for c in cases if c["query"] == query), {})
        return rag.rank_docs(query, docs, k=k, subject=case.get("subject"), min_score=0.05)

    return asyncio.run(evaluate(cases=cases, k=k, retrieve_fn=retrieve_fn, min_hit_rate=min_hit_rate))


def to_markdown(report: dict) -> str:
    lines = [
        "# RAG 检索评测报告",
        "",
        f"- 评测用例：{report['total']} 条，Top-{report['k']}",
        f"- Hit@{report['k']}：**{report['hitRate'] * 100:.1f}%**（{report['hits']}/{report['total']}，阈值 {report['minHitRate'] * 100:.0f}%）",
        f"- MRR：**{report['mrr']:.3f}**",
        f"- 平均检索延迟：**{report['avgLatencyMs']} ms**",
        f"- 结论：{'通过' if report['passed'] else '未通过'}",
        "",
        "| # | 查询 | 科目 | 命中 | 排名 | 延迟(ms) | Top1 类型 | Top1 标题 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for i, row in enumerate(report["rows"], 1):
        title = str(row.get("topTitle", "")).replace("|", "\\|")[:48]
        lines.append(
            f"| {i} | {row['query']} | {row.get('subject', '')} | {'✅' if row['hit'] else '❌'} | "
            f"{row['rank'] or '—'} | {row['latencyMs']} | {row['topType']} | {title} |"
        )
    lines += ["", "> 注：第 1 条查询包含 RAG 索引首次构建耗时，其余为热检索延迟。"]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG 检索评测（Hit@k / MRR / 延迟）")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--min-hit-rate", type=float, default=0.6)
    parser.add_argument("--out", default="", help="将 Markdown 报告写入指定路径")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    report = asyncio.run(evaluate(k=args.k, min_hit_rate=args.min_hit_rate))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(to_markdown(report))
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False, indent=2))
    for row in report["rows"]:
        print(("PASS" if row["hit"] else "MISS"), f"rank={row['rank']}", f"{row['latencyMs']}ms", row["query"])
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
