# -*- coding: utf-8 -*-
"""演示账号与演示学习数据初始化（幂等）。"""
import json
from datetime import timedelta
from typing import Any

from fastapi import HTTPException

from . import ai_engine, persistence
from .auth import find_user_by_student_id, load_user, new_user_document, save_user
from .catalog import catalog
from .config import settings
from .services import (
    add_or_update_vocab,
    apply_result_effects,
    build_ai_context,
    flatten_track_nodes,
    grade_attempt,
    k_activity,
    k_ai_messages,
    k_ai_sessions,
    k_attempt,
    k_attempts,
    k_notes,
    k_plan,
    k_route_progress,
    k_video_progress,
    k_vocab,
)
from .store import store
from .utils import date_str, dt_iso, now, now_iso

DEMO_NOTES = [
    {
        "id": "note_demo_1", "title": "数据结构 · 单链表与双指针模板",
        "subject": "408", "tags": ["数据结构", "单链表", "双指针", "算法模板"],
        "source": {"type": "video", "id": "v-ds-01", "title": "线性表与链表：头结点、插入删除与常考变形"},
        "content": "## 单链表核心操作\n\n### 1. 插入（先连后断）\n```c\ns->next = p->next;\np->next = s;\n```\n> 两句顺序不能反，否则会丢失 p 后面的整条链。\n\n### 2. 删除 p 的后继 q\n```c\nq = p->next;\np->next = q->next;\nfree(q);\n```\n\n### 3. 就地逆置（三指针）\n- `pre = NULL; cur = L->next;`\n- 循环中先用 `next` 保存后继，再令 `cur->next = pre`\n- 结束后 `L->next = pre`\n\n### 4. 快慢指针\n- 找中间结点：慢指针走一步，快指针走两步\n- 判断有环：快慢指针相遇则有环\n- 找倒数第 k 个：快指针先走 k 步，再同步走\n\n### 易错点\n- 平均移动次数：等概率插入为 n/2，删除为 (n-1)/2\n- 带头结点判空：`head->next == NULL`",
        "createdOffset": -6, "updatedOffset": -1,
    },
    {
        "id": "note_demo_2", "title": "计组 · Cache 三种映射方式对比",
        "subject": "408", "tags": ["计组", "Cache", "组相联", "地址划分"],
        "source": {"type": "video", "id": "v-co-01", "title": "Cache 映射方式、地址划分与命中率计算"},
        "content": "## 三种映射方式\n\n| 方式 | 主存块放置位置 | 地址划分 | 冲突 | 比较器 |\n| --- | --- | --- | --- | --- |\n| 直接映射 | 固定行：块号 mod 行数 | 标记 + 行号 + 块内地址 | 高 | 1 个 |\n| 全相联 | 任意行 | 标记 + 块内地址 | 低 | 全部行 |\n| k 路组相联 | 组号定位组，组内任意 | 标记 + 组号 + 块内地址 | 中 | k 个 |\n\n### 计算步骤\n1. 块内地址位 = log₂(块大小)\n2. 行数 = Cache 数据区 ÷ 块大小\n3. 组数 = 行数 ÷ 路数，组号位 = log₂(组数)\n4. 标记位 = 主存地址位 − 组号位 − 块内地址位\n\n### 例题\n32 位主存，32KB Cache，块 64B，4 路组相联：\n- 行数 = 512，组数 = 128 → 组号 7 位\n- 块内 6 位 → 标记 32 − 7 − 6 = **19 位**\n\n### 写策略\n- 写直达：同时写 Cache 与主存，不需要脏位\n- 写回：只写 Cache，被替换且脏位为 1 时写回主存，需要 1 位脏位",
        "createdOffset": -5, "updatedOffset": -2,
    },
    {
        "id": "note_demo_3", "title": "高数 · 极限计算：先定型，再选法",
        "subject": "math", "tags": ["高数", "极限", "等价无穷小", "泰勒"],
        "source": {"type": "video", "id": "v-math-01", "title": "高数 · 极限计算七大方法：先定型，再选法"},
        "content": "## 极限题固定流程\n\n**先定型 → 再化简 → 后选法**\n\n### 常用等价无穷小（x→0）\n- sin x ~ x\n- tan x ~ x\n- 1 − cos x ~ x²/2\n- ln(1+x) ~ x\n- e^x − 1 ~ x\n\n### 泰勒展开（加减法优先）\n- e^x = 1 + x + x²/2 + x³/6 + o(x³)\n- sin x = x − x³/6 + o(x³)\n- cos x = 1 − x²/2 + x⁴/24 + o(x⁴)\n\n### 1^∞ 型\nlim u^v = e^{lim v(u−1)}（u→1，v→∞）\n\n### 错题提醒\n- (tan x − sin x)/x³ = tan x(1−cos x)/x³ → 1/2\n- 加减项不能随意替换等价无穷小，首项抵消时改用泰勒\n- 非零因子先算出来，不要卷进洛必达",
        "createdOffset": -4, "updatedOffset": -2,
    },
    {
        "id": "note_demo_4", "title": "英语二 · 阅读主旨题与干扰项特征",
        "subject": "english", "tags": ["英语二", "阅读", "主旨题", "干扰项"],
        "source": {"type": "video", "id": "v-eng-01", "title": "英语二阅读 · 主旨题、段落逻辑与干扰项特征"},
        "content": "## 阅读做题流程\n1. 读题干，划定位词（人名、地名、数字、核心名词）\n2. 回原文定位到句，再扩展到句群\n3. 选项与原文逐词比对，正确答案多是**同义改写**\n\n## 主旨题\n- 首段转折句（but / however / yet）之后常是全文主旨\n- 各段首句串联，看是否围绕同一中心\n- 选项排除：过窄、过宽、偷换概念\n\n## 四类干扰项\n- **绝对化**：all, never, only, must\n- **反向干扰**：与原文相反，或因果颠倒\n- **无中生有**：原文未提或强加因果\n- **过度推断**：原文说“可能”，选项说“必然”\n\n> 看到与原文一模一样的句子要警惕；看到 never 等绝对词先打问号。",
        "createdOffset": -3, "updatedOffset": -1,
    },
    {
        "id": "note_demo_5", "title": "政治 · 马原易混概念：普遍性寓于特殊性之中",
        "subject": "politics", "tags": ["政治", "马原", "矛盾观", "易混点"],
        "source": {"type": "paper", "id": "paper-politics-2026", "title": "2026 年思想政治理论真题精编"},
        "content": "## 矛盾普遍性与特殊性\n\n- 普遍性 = 共性，特殊性 = 个性\n- **共性寓于个性之中**，并通过个性表现出来\n- 方法论：具体问题具体分析；一切从实际出发、实事求是\n\n### 分析题答题结构\n1. 原理：矛盾的普遍性与特殊性辩证统一\n2. 方法论：具体问题具体分析\n3. 结合材料：共同任务（普遍性）+ 各地差异（特殊性）\n4. 结论：因地制宜，反对一刀切\n\n### 易错点\n- ❌ 特殊性寓于普遍性之中\n- ✅ 普遍性寓于特殊性之中\n- 内因是事物发展的根据，外因是条件，外因通过内因起作用\n\n### 关联错题\n2026 政治分析题「因地制宜发展新质生产力」——已收录错题本。",
        "createdOffset": -2, "updatedOffset": 0,
    },
]

VOCAB_SEED = [
    ("eng-2026-text1", "spring to mind", "熟悉", 3, 2),
    ("eng-2026-text1", "quaint", "生疏", 1, 0),
    ("eng-2026-text1", "commission", "生疏", 0, 0),
    ("eng-2026-text1", "instinctively", "熟悉", 2, 2),
    ("eng-2026-text2", "guidance", "掌握", 4, 3),
    ("eng-2026-text2", "engage with", "生疏", 1, 1),
    ("eng-2026-text2", "isolated", "熟悉", 2, 1),
    ("eng-2026-text2", "confidential", "生疏", 0, 0),
    ("eng-2026-text3", "launch", "掌握", 3, 2),
    ("eng-2026-text3", "sustainable", "熟悉", 2, 1),
    ("eng-2025-text1", "anchor", "生疏", 0, 0),
    ("eng-2025-text1", "ubiquity", "生疏", 1, 0),
]


async def ensure_demo_is_plain_user(user: dict) -> bool:
    """演示账号永远是普通用户：存量数据里若带管理员角色，在这里降回去。"""
    if user.get("role") != "admin":
        return False
    user["role"] = "user"
    user["updatedAt"] = now_iso()
    await save_user(user)
    return True


async def demote_demo_on_startup() -> bool:
    """启动时修复存量演示账号的权限，不触发演示数据初始化。"""
    try:
        user = await load_user(settings.demo_uid)
    except Exception:
        return False
    if not user or not user.get("isDemo"):
        return False
    return await ensure_demo_is_plain_user(user)


async def ensure_demo() -> dict:
    existing_uid = await store.r.get(f"student:{settings.demo_student_id}") or await store.r.get(f"email:{settings.demo_email}")
    if existing_uid:
        user = await store.get_json(f"user:{existing_uid}")
        if user:
            await ensure_demo_is_plain_user(user)
            return user
    # Redis 不可用/被清空时，尝试从 MySQL 恢复演示账号
    _, db_user = await find_user_by_student_id(settings.demo_student_id)
    if db_user:
        await ensure_demo_is_plain_user(db_user)
        return db_user
    if not settings.seed_demo:
        raise HTTPException(status_code=403, detail="演示账号已被禁用（SEED_DEMO=false）")

    uid = settings.demo_uid
    user = new_user_document(
        uid, "林知远", settings.demo_student_id, settings.demo_school, settings.demo_password,
        email=settings.demo_email, is_demo=True,
    )
    user.update({
        "avatarColor": "#C9502C",
        "bio": "目标华科计专。408 与数学二稳步推进，英语阅读每天不断，政治稳步积累。",
        "targetMajor": "计算机技术（085404）",
        "examYear": 2028,
        "examDate": "2027-12-25",
        "dailyGoalMinutes": 300,
        "weeklyGoalQuestions": 120,
    })

    # 目标院校：华中科技大学
    schools = await catalog.schools(keyword="华中科技大学")
    if schools.get("items"):
        s = schools["items"][0]
        user["targetSchoolId"] = s["id"]
        user["targetSchoolName"] = s["name"]

    await store.set_json(f"user:{uid}", user)
    await store.r.set(f"student:{settings.demo_student_id}", uid)
    await store.r.set(f"email:{settings.demo_email}", uid)
    # 同步写入 MySQL（users 表），保证账号持久化
    await save_user(user)

    # ---------------- 路线进度 ----------------
    routes = (await catalog.routes()).get("tracks", [])
    done_counts = {"ds": 7, "co": 4, "os": 3, "cn": 2, "math": 8, "english": 6, "politics": 4}
    base = now()
    for track in routes:
        nodes = flatten_track_nodes(track)
        cnt = done_counts.get(track["id"], 3)
        for idx, node in enumerate(nodes[:cnt]):
            ts = base - timedelta(days=max(0, 12 - idx // 2), hours=3)
            await store.r.hset(k_route_progress(uid), node["id"], dt_iso(ts))

    # ---------------- 视频进度 ----------------
    video_done = [
        ("v-ds-01", 100, 3, 3, 6),
        ("v-co-01", 67, 2, 3, 5),
        ("v-math-01", 100, 3, 3, 4),
        ("v-eng-01", 67, 2, 3, 3),
        ("v-pol-01", 100, 3, 3, 2),
    ]
    for vid, quiz_score, correct, total, days_ago in video_done:
        ts = dt_iso(base - timedelta(days=days_ago, hours=2))
        await store.hset_json(k_video_progress(uid), vid, {
            "videoId": vid, "completed": True, "quizScore": quiz_score,
            "correctCount": correct, "totalCount": total, "completedAt": ts, "watchedAt": ts,
        })

    # ---------------- 笔记 ----------------
    for n in DEMO_NOTES:
        created = dt_iso(base + timedelta(days=n["createdOffset"], hours=1))
        updated = dt_iso(base + timedelta(days=n["updatedOffset"], hours=2))
        doc = {
            "id": n["id"], "userId": uid, "title": n["title"], "subject": n["subject"],
            "tags": n["tags"], "content": n["content"], "source": n["source"],
            "createdAt": created, "updatedAt": updated,
        }
        await store.hset_json(k_notes(uid), n["id"], doc)
        await persistence.persist_note(uid, doc)

    # ---------------- 生词本 ----------------
    paper_vocab_cache: dict[str, dict] = {}
    for passage_id, word, status, review_count, days_ago in VOCAB_SEED:
        parts = passage_id.split("-")
        paper_id = f"paper-english-{parts[1]}" if len(parts) > 1 and parts[0] == "eng" else passage_id.replace("passage-", "paper-").replace("paper-en-", "paper-english-")
        if paper_id not in paper_vocab_cache:
            full = await catalog.paper_full(paper_id)
            paper_vocab_cache[paper_id] = {ps["id"]: ps for ps in full.get("passages", [])}
        passage = paper_vocab_cache[paper_id].get(passage_id)
        if not passage:
            continue
        info = (passage.get("vocab") or {}).get(word)
        if not info:
            continue
        doc = await add_or_update_vocab(
            uid, word, {**info, "displayWord": word},
            source={"type": "paper", "id": paper_id, "title": f"英语二真题精编 · {passage.get('title', '')}", "passageId": passage_id},
        )
        ts = dt_iso(base - timedelta(days=days_ago, hours=5))
        doc["status"] = status
        doc["reviewCount"] = review_count
        doc["lastReviewedAt"] = ts if review_count else None
        doc["addedAt"] = ts
        await store.hset_json(k_vocab(uid), word, doc)
        await persistence.persist_vocab(uid, doc)

    # ---------------- 做题记录（真实判分） ----------------
    video_titles = await catalog.video_titles()
    attempt_specs = [
        {
            "id": "att_demo_math_2025", "paperId": "paper-math-2025", "days_ago": 4, "elapsed": 4260,
            "answers": {
                "math-2025-01": "A", "math-2025-02": "x^2+1", "math-2025-03": "B", "math-2025-04": "B",
                "math-2025-05": "联立得交点为 x=0 与 x=2。面积 S = ∫₀²(2x−x²)dx = 4/3。绕 x 轴旋转，外半径 2x，内半径 x²，V = π∫₀²(2x−x²)²dx。",
                "math-2025-06": "特征值为 1 和 3，对应特征向量分别为 (1,-1) 与 (1,1)。令 P 为特征向量组成的矩阵，则 A^10 = P·diag(1,3^10)·P^{-1}。",
            },
        },
        {
            "id": "att_demo_408_2026", "paperId": "paper-408-2026", "days_ago": 2, "elapsed": 5460,
            "answers": {
                "408-2026-01": "A", "408-2026-02": "C", "408-2026-03": "B", "408-2026-04": "B",
                "408-2026-05": "C", "408-2026-06": "B",
                "408-2026-07": "可以用摩尔投票法：维护两个候选元素和对应计数，遍历数组，遇到相同元素计数加一，否则计数减一抵消；第一遍结束后对候选元素再验证出现次数是否超过 n/3。时间复杂度 O(n)，空间复杂度 O(1)。",
                "408-2026-08": "Cache 共有 256 组，组号 8 位，标记 11 位。页内偏移 12 位，虚拟页号 20 位。LRU 置换的缺页次数为 7 次。",
            },
        },
        {
            "id": "att_demo_english_2026", "paperId": "paper-english-2026", "days_ago": 1, "elapsed": 4980,
            "answers": {
                "english-2026-01": "B", "english-2026-02": "A", "english-2026-03": "B", "english-2026-04": "C",
                "english-2026-05": "真正的进步取决于管理者以结果来评价员工，也取决于员工能否安心下线。",
                "english-2026-06": "Dear Director,\n\nI am writing to suggest two improvements to our library. First, we should add more quiet study areas with power outlets, because many students have to compete for seats near sockets. Second, it would be helpful to set up small group discussion rooms that can be booked online, since group projects are becoming increasingly common. I would appreciate it if you could take my suggestions into consideration.\n\nYours sincerely,\nLi Ming",
            },
        },
    ]

    for spec in attempt_specs:
        paper = await catalog.paper_full(spec["paperId"])
        submitted = base - timedelta(days=spec["days_ago"], hours=3)
        started = submitted - timedelta(seconds=spec["elapsed"])
        attempt = {
            "id": spec["id"], "userId": uid, "paperId": paper["id"], "paperTitle": paper["title"],
            "subject": paper["subject"], "subjectName": paper["subjectName"], "mode": "paper",
            "questionId": None, "questionNumber": None, "startedAt": dt_iso(started),
            "submittedAt": dt_iso(submitted), "durationSec": paper.get("durationMin", 180) * 60,
            "elapsedSec": spec["elapsed"], "status": "completed", "answers": spec["answers"], "result": None,
        }
        result = grade_attempt(paper, attempt, spec["answers"], spec["elapsed"], video_titles)
        attempt["result"] = result
        await store.set_json(k_attempt(spec["id"]), attempt)
        await store.r.lpush(k_attempts(uid), spec["id"])
        await persistence.persist_attempt(attempt)
        await apply_result_effects(uid, attempt, result, activity_day=submitted.date().isoformat(), add_activity=False)

    # ---------------- 每日活动（用于周曲线、连续学习天数） ----------------
    activity_seed = [
        (0, 165, 18, 1, 2), (1, 230, 26, 1, 1), (2, 185, 22, 0, 0), (3, 260, 30, 1, 0),
        (4, 150, 16, 0, 1), (5, 205, 24, 1, 0), (6, 95, 10, 0, 0),
    ]
    for days_ago, minutes, questions, videos, notes in activity_seed:
        await store.hset_json(k_activity(uid), date_str(-days_ago), {
            "minutes": minutes, "questions": questions, "videos": videos, "notes": notes,
        })

    # ---------------- 今日计划（基于演示数据生成） ----------------
    await store.delete(k_plan(uid))

    # ---------------- AI 会话种子 ----------------
    ctx = await build_ai_context(uid, user)
    answer = await ai_engine.tutor_answer("分析我最近的薄弱点", ctx)
    session_id = "ai_demo_1"
    created = dt_iso(base - timedelta(hours=5))
    session = {
        "id": session_id, "title": "最近薄弱点诊断", "createdAt": created, "updatedAt": created,
        "preview": answer["reply"].replace("\n", " ")[:80],
    }
    await store.hset_json(k_ai_sessions(uid), session_id, session)
    messages = [
        {"role": "user", "content": "分析我最近的薄弱点", "createdAt": created},
        {"role": "assistant", "content": answer["reply"], "createdAt": created, "mode": answer.get("mode", "local"), "suggestions": answer.get("suggestions", [])},
    ]
    for m in messages:
        await store.r.rpush(k_ai_messages(uid, session_id), json.dumps(m, ensure_ascii=False))

    return user
