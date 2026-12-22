# -*- coding: utf-8 -*-
"""判分、AI 错因分析、AI 讲解微课脚本与套卷报告生成。"""
import re
import unicodedata
from collections import defaultdict
from typing import Any

SUBJECT_NAMES = {"politics": "思想政治理论", "english": "英语二", "math": "数学二", "408": "408 计算机学科专业基础"}
TYPE_LABELS = {"single": "单项选择题", "multi": "多项选择题", "fill": "填空题", "essay": "主观题"}
ERROR_SUGGESTIONS = {
    "概念混淆": "回到讲义重新辨析相近概念，用对比表整理差异，再完成 3 道同类选择题。",
    "计算失误": "把本题重算一遍并写出每一步，整理易错计算点，限时完成 3 道同类计算题。",
    "逻辑推理": "先写出推理链条的每一步依据，再对照解析找出断裂处，补做 2 道同类题。",
    "审题偏差": "训练圈画题干关键词（如“错误的是”“不正确”“主要”），再回看本题设问。",
    "记忆偏差": "把该考点做成记忆卡片，当天、次日、隔三天各复习一次。",
    "步骤不完整": "对照参考答案补齐步骤，特别注意条件验证、分类讨论与最终结论。",
    "要点遗漏": "按“原理/要点 + 材料/展开 + 结论”重写一遍答案，确保要点齐全。",
    "定位偏差": "回原文定位题干关键词所在句，比对选项与原文的差异，再重做本题。",
    "同义替换未识别": "整理本题的正确项同义改写，并把干扰项改写的破绽标注出来。",
    "主旨把握偏差": "重读首段转折句、尾段总结句与各段首句，用一句话概括全文后再选。",
    "过度推断": "区分原文陈述与选项推断，标出选项中超出原文的修饰词（必然、完全、所有等）。",
    "结构不完整": "对照范文检查段落结构与衔接词，补写缺失段落后再提交一次。",
    "未作答": "先独立完成本题，再对照解析定位卡点，不要留空。",
}


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        value = "".join(str(v) for v in value)
    s = unicodedata.normalize("NFKC", str(value)).lower()
    s = (s.replace("²", "^2").replace("³", "^3").replace("−", "-").replace("–", "-").replace("—", "-")
         .replace("√", "sqrt").replace("π", "pi").replace("×", "*").replace("·", "*").replace("÷", "/")
         .replace("≤", "<=").replace("≥", ">=").replace("≠", "!=").replace("∞", "inf").replace("$", ""))
    s = re.sub(r"\\(?:left|right|,|;|!|\s)", "", s)
    s = re.sub(r"\s+", "", s)
    # 保留字母、数字、汉字与常见数学/比较符号，其余标点全部去掉
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff+\-=^/*()<>!.\[\]]", "", s)
    return s


def _raw_units(text: str) -> set[str]:
    """提取用于主观题要点模糊覆盖的关键词（英文词、数字与中文二元组）。"""
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    units: set[str] = set()
    for w in re.findall(r"[a-z]{3,}", s):
        if w not in {"the", "and", "for", "are", "with", "that", "this", "from", "have", "has", "was", "were", "will", "can", "you", "your", "our", "their", "not", "but", "they"}:
            units.add(w)
    for n in re.findall(r"\d+(?:\.\d+)?", s):
        if len(n) >= 1:
            units.add(n)
    for seg in re.findall(r"[\u4e00-\u9fff]+", s):
        if len(seg) == 1:
            units.add(seg)
        else:
            units.update(seg[i:i + 2] for i in range(len(seg) - 1))
    return units


def _point_matched(point: str, norm_user: str, user_units: set[str]) -> bool:
    """要点匹配：先精确/同义包含；长要点（参考答案分点、范文段落、译文）按关键词覆盖模糊匹配。"""
    alternatives = [normalize_text(a) for a in str(point).split("|") if normalize_text(a)]
    if any(alt and alt in norm_user for alt in alternatives):
        return True
    for alt in str(point).split("|"):
        units = _raw_units(alt)
        if len(units) < 4:
            continue
        overlap = len(units & user_units) / len(units)
        if len(units) <= 8:
            threshold = 0.6
        elif len(units) <= 20:
            threshold = 0.42
        else:
            threshold = 0.32
        if overlap >= threshold:
            return True
    return False


def normalize_multi(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        letters = "".join(str(v) for v in value)
    else:
        letters = str(value or "")
    letters = re.sub(r"[^A-Za-z]", "", letters).upper()
    return "".join(sorted(set(letters)))


def split_sentences(text: str, max_items: int = 4, limit: int = 100) -> list[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[。；;！？!?])|\n+", text)
    out: list[str] = []
    for p in parts:
        p = p.strip(" \t\r\n；;")
        if len(p) < 4:
            continue
        if len(p) > limit:
            p = p[: limit - 1].rstrip() + "…"
        out.append(p)
        if len(out) >= max_items:
            break
    if not out:
        out = [text[:limit]]
    return out


def split_process(text: str, max_items: int = 6, limit: int = 110) -> list[str]:
    if not text:
        return []
    raw_lines = [l.strip() for l in str(text).split("\n") if l.strip()]
    parts: list[str] = []
    for line in raw_lines:
        if len(line) <= limit:
            parts.append(line)
        else:
            # 长段落按分号或句号继续切分
            for seg in re.split(r"(?<=[；;。])", line):
                seg = seg.strip()
                if seg:
                    parts.append(seg)
    out: list[str] = []
    for p in parts:
        if len(p) < 3:
            continue
        if len(p) > limit:
            p = p[: limit - 1].rstrip() + "…"
        out.append(p)
        if len(out) >= max_items:
            break
    if not out:
        out = [str(text)[:limit]]
    return out


def grade_question(question: dict, user_answer: Any) -> dict:
    qtype = question.get("type")
    max_score = float(question.get("score", 0) or 0)
    raw = user_answer if user_answer is not None else ""
    result = {
        "isCorrect": False,
        "scoreAwarded": 0.0,
        "maxScore": max_score,
        "coverage": 0.0,
        "unanswered": False,
        "matchedPoints": [],
        "missedPoints": [],
    }
    if qtype == "essay":
        answer_text = str(raw or "").strip()
        if not answer_text:
            result["unanswered"] = True
            result["missedPoints"] = list(question.get("scorePoints", []))
            return result
        norm_user = normalize_text(answer_text)
        user_units = _raw_units(answer_text)
        points = question.get("scorePoints", [])
        matched, missed = [], []
        for point in points:
            if _point_matched(point, norm_user, user_units):
                matched.append(point)
            else:
                missed.append(point)
        total = len(points) or 1
        coverage = len(matched) / total
        # 篇幅奖励：答案达到参考答案一定篇幅时，视为表达更完整
        ref_norm = normalize_text(question.get("answer", ""))
        if ref_norm and len(norm_user) >= 0.55 * len(ref_norm):
            coverage += 0.06
        if ref_norm and len(norm_user) >= 0.8 * len(ref_norm):
            coverage += 0.04
        coverage = min(1.0, coverage)
        awarded = min(max_score, round(max_score * coverage * 2) / 2)
        result.update({
            "isCorrect": coverage >= 0.6,
            "scoreAwarded": awarded,
            "coverage": round(coverage, 3),
            "matchedPoints": matched,
            "missedPoints": missed,
        })
        return result

    if qtype == "multi":
        user = normalize_multi(raw)
        if not user:
            result["unanswered"] = True
            return result
        correct = normalize_multi(question.get("answer"))
        result["isCorrect"] = user == correct
        result["scoreAwarded"] = max_score if result["isCorrect"] else 0.0
        result["coverage"] = 1.0 if result["isCorrect"] else 0.0
        return result

    if qtype == "single":
        user = str(raw or "").strip().upper()
        if not user:
            result["unanswered"] = True
            return result
        user = user[:1]
        correct = str(question.get("answer", "")).strip().upper()
        result["isCorrect"] = user == correct
        result["scoreAwarded"] = max_score if result["isCorrect"] else 0.0
        result["coverage"] = 1.0 if result["isCorrect"] else 0.0
        return result

    if qtype == "fill":
        user_text = str(raw or "").strip()
        if not user_text:
            result["unanswered"] = True
            return result
        user = normalize_text(user_text)
        accepted = question.get("acceptedAnswers") or [question.get("answer", "")]
        candidates = {normalize_text(a) for a in accepted}
        candidates.add(normalize_text(question.get("answer", "")))
        candidates.discard("")
        result["isCorrect"] = user in candidates
        result["scoreAwarded"] = max_score if result["isCorrect"] else 0.0
        result["coverage"] = 1.0 if result["isCorrect"] else 0.0
        return result

    return result


def format_user_answer(question: dict, user_answer: Any) -> str:
    if user_answer is None:
        return ""
    if isinstance(user_answer, (list, tuple, set)):
        if question.get("type") == "multi":
            return normalize_multi(user_answer)
        return "；".join(str(v) for v in user_answer)
    text = str(user_answer).strip()
    if question.get("type") == "multi":
        return normalize_multi(text)
    return text


def analyze_error(question: dict, user_answer: Any, grade: dict, video_title: str | None = None) -> dict:
    qtype = question.get("type")
    correct_answer = str(question.get("answer", ""))
    user_display = format_user_answer(question, user_answer)
    kp = question.get("knowledgePoints", []) or [question.get("module", "综合")]
    explanation = question.get("explanation", {})
    error_type = question.get("errorType") or "概念不清"
    detail_parts: list[str] = []

    if grade.get("unanswered"):
        error_type = "未作答"
        detail_parts.append("本题未作答。考试中遇到难题可以先标记跳过，但不要留空；选择题即使不确定也应有排除依据地作答。")
    elif qtype == "single":
        detail_parts.append(f"你选择了 {user_display or '（空）'}，正确答案是 {correct_answer}。")
    elif qtype == "multi":
        detail_parts.append(f"你选择了 {user_display or '（空）'}，正确答案是 {correct_answer}。多项选择题漏选、多选、错选均不得分。")
    elif qtype == "fill":
        detail_parts.append(f"你的答案「{user_display}」与参考答案「{correct_answer}」不一致。")
    else:
        missed = grade.get("missedPoints", [])
        total = len(question.get("scorePoints", [])) or 1
        matched = len(grade.get("matchedPoints", []))
        detail_parts.append(f"要点覆盖 {matched}/{total}，AI 估分 {grade.get('scoreAwarded', 0)}/{grade.get('maxScore', 0)} 分。")
        if missed:
            shown = "、".join(str(m).split("|")[0] for m in missed[:4])
            detail_parts.append(f"遗漏要点：{shown}。")
    pitfall = explanation.get("pitfalls")
    if pitfall and not grade.get("isCorrect"):
        detail_parts.append(f"易错提醒：{pitfall}")

    if grade.get("isCorrect"):
        error_type = "掌握良好"
        if qtype == "essay" and grade.get("missedPoints"):
            detail_parts = [f"整体作答正确，但仍有提升空间：要点覆盖 {len(grade.get('matchedPoints', []))}/{len(question.get('scorePoints', []))}。"]
            shown = "、".join(str(m).split("|")[0] for m in grade.get("missedPoints", [])[:3])
            detail_parts.append(f"可补充要点：{shown}。")
        else:
            detail_parts = ["答案正确，思路清晰。建议对照解析检查自己的推导过程是否完整，并尝试总结同类题的通用方法。"]

    suggestion = ERROR_SUGGESTIONS.get(error_type, "对照解析逐项订正，并完成 2 道同类题巩固。")
    if not grade.get("isCorrect") and video_title:
        suggestion = f"先回看《{video_title}》，" + suggestion
    return {
        "isCorrect": grade.get("isCorrect", False),
        "errorType": error_type,
        "errorPoints": detail_parts,
        "weakPoints": kp,
        "suggestion": suggestion,
        "masteryDelta": 5 if grade.get("isCorrect") else (-8 if grade.get("unanswered") else -5),
        "correctAnswer": correct_answer,
        "userAnswer": user_display,
    }


def build_micro_lesson(question: dict) -> dict:
    kp = question.get("knowledgePoints") or [question.get("module", "综合")]
    explanation = question.get("explanation", {})
    qtype_label = TYPE_LABELS.get(question.get("type"), "题目")
    stem_clean = re.sub(r"\s+", " ", str(question.get("stem", ""))).strip()
    stem_short = stem_clean[:72] + ("…" if len(stem_clean) > 72 else "")
    answer = str(question.get("answer", ""))
    answer_short = re.sub(r"\s+", " ", answer)[:64] + ("…" if len(answer) > 64 else "")
    approach = str(explanation.get("approach", ""))
    process = str(explanation.get("process", ""))
    pitfalls = str(explanation.get("pitfalls", ""))
    approach_points = split_sentences(approach, max_items=3, limit=84)
    process_points = split_process(process, max_items=5, limit=92)

    scenes = [
        {
            "kicker": "01 / 审题定位",
            "title": "这道题在考什么",
            "narration": f"这道题考查{'、'.join(kp[:2])}，题型是{qtype_label}，分值 {question.get('score', 0)} 分。先看清题干的关键词和限制条件。",
            "bullets": [f"题型：{qtype_label} · {question.get('score', 0)} 分", f"题干：{stem_short}", f"考点：{' · '.join(kp[:3])}"],
            "tip": "审题时先圈出关键词与限制条件",
            "duration": 8,
        },
        {
            "kicker": "02 / 破题思路",
            "title": "找到破题的切入点",
            "narration": approach[:120] if approach else "先回忆该考点对应的基本概念与方法，再决定解题路径。",
            "bullets": approach_points,
            "tip": "思路先行：先想清楚“为什么这样做”，再动笔",
            "duration": 10 + max(0, len(approach) // 45),
        },
        {
            "kicker": "03 / 解题过程",
            "title": "一步一步推下去",
            "narration": "下面按步骤展开，重点看每一步的依据和关键变形。",
            "bullets": process_points,
            "tip": "大题按步给分，关键步骤与结论都要写清楚",
            "duration": 13 + max(0, len(process) // 55),
        },
        {
            "kicker": "04 / 易错提醒",
            "title": "避开命题人设下的坑",
            "narration": pitfalls[:120] if pitfalls else "最后检查答案是否符合题意，注意边界与单位。",
            "bullets": [f"易错点：{pitfalls[:96]}" if pitfalls else "注意检查边界条件与最终结论", f"正确答案：{answer_short}"],
            "tip": f"答案：{answer_short}",
            "duration": 10,
        },
    ]
    for s in scenes:
        s["duration"] = int(max(6, min(24, s["duration"])))
    total = sum(s["duration"] for s in scenes)
    return {
        "questionId": question.get("id"),
        "title": f"AI 讲解 · {kp[0]}",
        "totalDuration": total,
        "scenes": scenes,
    }


def build_paper_report(paper: dict, items: list[dict], duration_sec: int, video_titles: dict[str, str]) -> dict:
    total_count = len(items)
    correct_count = sum(1 for i in items if i["isCorrect"])
    score = round(sum(i["scoreAwarded"] for i in items), 1)
    total_score = round(sum(i["maxScore"] for i in items), 1)
    accuracy = round(correct_count / total_count, 3) if total_count else 0.0
    score_rate = round(score / total_score, 3) if total_score else 0.0

    module_stats: dict[str, dict] = defaultdict(lambda: {"total": 0, "correct": 0, "score": 0.0, "maxScore": 0.0, "wrongNumbers": []})
    kp_stats: dict[str, dict] = defaultdict(lambda: {"total": 0, "wrong": 0, "correct": 0, "numbers": []})

    error_points = []
    for item in items:
        module = item.get("module") or item.get("subSubjectName") or "综合"
        ms = module_stats[module]
        ms["total"] += 1
        ms["correct"] += 1 if item["isCorrect"] else 0
        ms["score"] += item["scoreAwarded"]
        ms["maxScore"] += item["maxScore"]
        if not item["isCorrect"]:
            ms["wrongNumbers"].append(item["number"])
        for kp in item.get("knowledgePoints") or [module]:
            ks = kp_stats[kp]
            ks["total"] += 1
            ks["correct"] += 1 if item["isCorrect"] else 0
            if not item["isCorrect"]:
                ks["wrong"] += 1
                ks["numbers"].append(item["number"])
        if not item["isCorrect"]:
            error_points.append({
                "questionId": item["questionId"],
                "number": item["number"],
                "knowledgePoint": (item.get("knowledgePoints") or [module])[0],
                "errorType": item.get("errorType") or "概念不清",
                "detail": " ".join(item.get("aiAnalysis", {}).get("errorPoints", [])),
                "userAnswer": item.get("userAnswer", ""),
                "correctAnswer": item.get("correctAnswer", ""),
                "suggestion": item.get("aiAnalysis", {}).get("suggestion", ""),
            })

    weak_points = []
    for name, ks in kp_stats.items():
        acc = ks["correct"] / ks["total"] if ks["total"] else 1.0
        if ks["wrong"] > 0 and acc < 0.85:
            weak_points.append({
                "name": name,
                "accuracy": round(acc, 3),
                "wrongCount": ks["wrong"],
                "total": ks["total"],
                "numbers": sorted(set(ks["numbers"])),
            })
    weak_points.sort(key=lambda x: (x["accuracy"], -x["wrongCount"]))

    weak_directions = []
    for name, ms in module_stats.items():
        acc = ms["correct"] / ms["total"] if ms["total"] else 0.0
        level = "稳固" if acc >= 0.8 else ("待加强" if acc >= 0.6 else "薄弱")
        weak_directions.append({
            "name": name,
            "accuracy": round(acc, 3),
            "correct": ms["correct"],
            "total": ms["total"],
            "wrongNumbers": sorted(set(ms["wrongNumbers"])),
            "level": level,
        })
    weak_directions.sort(key=lambda x: x["accuracy"])

    recommended_videos: list[dict] = []
    seen_videos: set[str] = set()
    for item in items:
        if item["isCorrect"]:
            continue
        vid = item.get("videoId")
        if not vid or vid in seen_videos:
            continue
        seen_videos.add(vid)
        recommended_videos.append({
            "videoId": vid,
            "title": video_titles.get(vid, "相关精讲视频"),
            "reason": f"第 {item['number']} 题出错（{item.get('errorType', '需巩固')}），涉及「{(item.get('knowledgePoints') or ['相关考点'])[0]}」",
        })
        if len(recommended_videos) >= 4:
            break

    # 文字建议
    suggestions: list[str] = []
    if correct_count == total_count:
        suggestions.append("本次全部答对，说明主干知识掌握扎实。建议把用时与解析中的方法对照，尝试压缩选择题用时，并把本套题的高频考点整理成笔记。")
    else:
        if weak_directions and weak_directions[0]["level"] != "稳固":
            wd = weak_directions[0]
            nums = "、".join(str(n) for n in wd["wrongNumbers"][:4])
            suggestions.append(f"优先补强「{wd['name']}」：本套该模块正确率 {int(wd['accuracy'] * 100)}%，错题集中在第 {nums} 题，建议先回看对应精讲视频，再完成 5 道同类题。")
        if weak_points:
            wp = weak_points[0]
            suggestions.append(f"知识漏洞 top1 是「{wp['name']}」（{wp['wrongCount']}/{wp['total']} 错）。把该考点的定义、适用条件与典型陷阱各写一条笔记，24 小时内复刷一次。")
        type_counts: dict[str, int] = defaultdict(int)
        for ep in error_points:
            type_counts[ep["errorType"]] += 1
        if type_counts:
            top_type, cnt = max(type_counts.items(), key=lambda kv: kv[1])
            suggestions.append(f"本次最主要的失分类型是「{top_type}」（{cnt} 题）。{ERROR_SUGGESTIONS.get(top_type, '针对该类问题做专项训练。')}")
        if duration_sec > 0:
            mins = round(duration_sec / 60)
            suggestions.append(f"本套用时 {mins} 分钟。建议对照各题解析重新分配时间：选择题单题不超过 2 分钟，主观题先列要点再展开，留出 10 分钟检查。")
        suggestions.append("所有错题已自动收录到错题本，可在 AI 助教中继续追问「复盘我的错题」。")

    study_plan = []
    for idx, wp in enumerate(weak_points[:3]):
        study_plan.append({
            "day": f"第 {idx + 1} 天",
            "focus": wp["name"],
            "task": f"回看对应精讲视频 + 重做第 {'、'.join(str(n) for n in wp['numbers'][:3])} 题 + 完成 5 道同类练习",
        })
    if not study_plan:
        study_plan.append({"day": "第 1 天", "focus": "保持手感", "task": "二刷本套错题与标记题，整理 3 条方法卡，再开始下一套真题"})

    if score_rate >= 0.85:
        score_level = "表现优秀"
    elif score_rate >= 0.7:
        score_level = "基础扎实"
    elif score_rate >= 0.6:
        score_level = "及格边缘"
    else:
        score_level = "需要系统补强"

    wrong_nums = [str(i["number"]) for i in items if not i["isCorrect"]]
    if correct_count == total_count:
        summary = f"本次《{paper.get('title')}》得分 {score}/{total_score}（得分率 {int(score_rate * 100)}%），全部答对，整体表现优秀。建议继续用限时训练保持手感，并挑战下一套真题。"
    else:
        weak_names = "、".join(w["name"] for w in weak_directions[:2]) if weak_directions else "相关模块"
        summary = (
            f"本次《{paper.get('title')}》得分 {score}/{total_score}（得分率 {int(score_rate * 100)}%），"
            f"答对 {correct_count}/{total_count} 题，处于「{score_level}」区间。错题集中在第 {'、'.join(wrong_nums)} 题，"
            f"薄弱方向为{weak_names}。建议先回看错题解析与 AI 讲解，再按下方 3 天计划完成针对性补强。"
        )

    return {
        "summary": summary,
        "scoreLevel": score_level,
        "scoreRate": score_rate,
        "accuracy": accuracy,
        "errorPoints": error_points,
        "weakPoints": weak_points[:8],
        "weakDirections": weak_directions,
        "recommendedVideos": recommended_videos,
        "suggestions": suggestions,
        "studyPlan": study_plan,
    }
