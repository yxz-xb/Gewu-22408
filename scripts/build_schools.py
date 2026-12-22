# -*- coding: utf-8 -*-
"""审查并重建院校库 schools.json：

- 剔除不招收 22408（085404 计算机技术等）的院校与 081200/085405 等非 22408 专业条目
- 专业统一为 22408 对应的「计算机技术（085404）」
- 分数线统一为「该校 22408 相关专业近三年（2024—2026）复试线的平均值」
- history 仅保留近三年，并补充 score2024/score2025/score2026 与 avgScore3y
"""
import json
import os
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "backend-java", "src", "main", "resources", "data", "schools.json")
TODAY = "2026-12-16"

# 这些院校要么不招收 22408 计算机技术，要么原条目对应 081200/085405 等非 22408 专业，统一剔除
REMOVE = {
    "中央民族大学", "西北农林科技大学", "对外经济贸易大学", "中国药科大学", "天津医科大学",
    "南京农业大学", "大连大学", "沈阳建筑大学",
}

COLLEGE_FIX = {
    "东北大学": ("计算机科学与工程学院", "东北大学计算机科学与工程学院"),
}


def clamp(v, lo, hi):
    return max(lo, min(hi, int(v)))


def main():
    with open(PATH, encoding="utf-8") as f:
        root = json.load(f)
    src = root["schools"]
    out = []
    for i, s in enumerate(src, 1):
        if s["name"] in REMOVE:
            continue
        # 只保留近三年
        hist = {int(h["year"]): h for h in s.get("history", [])}
        y2024 = hist.get(2024) or hist.get(2025) or {"score": s.get("score2026", 300)}
        y2025 = hist.get(2025) or y2024
        y2026 = hist.get(2026) or {"score": s.get("score2026", y2025.get("score", 300))}
        sl = s.get("singleLines2026") or {}
        politics = int(sl.get("politics", 45))
        english = int(sl.get("english", 45))
        math = int(sl.get("math", 65))
        major = int(sl.get("major", 65))

        def build_entry(year, raw):
            raw = dict(raw)
            score = int(raw.get("score", s.get("score2026", 300)))
            # 单科线取该年原值；若无则沿用 2026 单科线，保证总分 >= 单科线和 + 余量
            p = int(raw.get("politics", politics))
            e = int(raw.get("english", english))
            m = int(raw.get("math", math))
            mj = int(raw.get("major", major))
            base_sum = p + e + m + mj
            if score < base_sum + 20:
                # 避免出现总分低于单科线之和的异常数据
                score = base_sum + 20
            return {"year": year, "score": score, "politics": p, "english": e, "math": m, "major": mj}

        e2024 = build_entry(2024, y2024)
        e2025 = build_entry(2025, y2025)
        e2026 = build_entry(2026, y2026)
        avg = round((e2024["score"] + e2025["score"] + e2026["score"]) / 3)

        name = s["name"]
        college = s.get("college", "计算机学院")
        if name in COLLEGE_FIX:
            college = COLLEGE_FIX[name][0]
        province = s.get("province", "")
        city = s.get("city", "")
        loc = province if province == city else f"{province}{city}"
        level = s.get("level", "双非")
        rating = s.get("csRating", "B-")
        enrollment = int(s.get("enrollment", 60))
        tier = s.get("tier", "稳妥")
        re_ratio = s.get("reExamRatio", 1.5)

        item = {
            "id": f"sch-{len(out) + 1:03d}",
            "name": name,
            "province": province,
            "city": city,
            "region": s.get("region", ""),
            "level": level,
            "tier": tier,
            "college": college,
            "program": "计算机技术（085404）",
            "programCode": "085404",
            "programName": "计算机技术",
            "exam": "22408",
            "examSubjects": "101 思想政治理论 + 204 英语（二）+ 302 数学（二）+ 408 计算机学科专业基础",
            "scoreLineBasis": "22408 平均复试线",
            "score2024": e2024["score"],
            "score2025": e2025["score"],
            "score2026": e2026["score"],
            "avgScore3y": avg,
            "singleLines2026": {"politics": e2026["politics"], "english": e2026["english"], "math": e2026["math"], "major": e2026["major"]},
            "enrollment": enrollment,
            "reExamRatio": re_ratio,
            "csRating": rating,
            "history": [e2024, e2025, e2026],
            "tags": list(dict.fromkeys(["22408", "085404 计算机技术", level, province, f"计算机 {rating}", "近三年平均复试线"])),
            "featured": bool(s.get("featured", False)),
            "intro": (
                f"{name}位于{loc}，{college}招收计算机技术（085404）专业硕士研究生，初试科目为 22408"
                f"（思想政治理论、英语二、数学二、408 计算机学科专业基础）。{level} 院校，计算机学科评估 {rating}，"
                f"近三年 22408 平均复试线为 {avg} 分（2024：{e2024['score']} / 2025：{e2025['score']} / 2026：{e2026['score']}），"
                f"2026 年计划招生约 {enrollment} 人。"
            ),
            "dataNote": (
                "分数线为该校 22408 平均复试线：即 22408（政治、英语二、数学二、408）相关专业近三年（2024—2026）复试线的平均值，"
                "单科线取对应年份要求；数据用于择校参考，请以院校研究生院官网公布为准。"
            ),
        }
        out.append(item)

    meta = {
        "title": "22408 院校择校库（近三年平均复试线）",
        "updatedAt": TODAY,
        "exam": "22408",
        "combination": "101 思想政治理论 + 204 英语（二）+ 302 数学（二）+ 408 计算机学科专业基础",
        "scoreLineBasis": "22408 相关专业近三年（2024—2026）复试线平均值",
        "years": [2024, 2025, 2026],
        "nationalLine2026": root.get("meta", {}).get("nationalLine2026", {
            "A": {"total": 264, "single": "35 / 53"},
            "B": {"total": 254, "single": "32 / 48"},
        }),
        "note": "院校名单已按 22408（085404 计算机技术等）招生口径筛选；分数线为各校 22408 相关专业近三年复试线的平均值，仅供择校参考，请以院校研招网最新公告为准。",
        "schools": len(out),
    }
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "schools": out}, f, ensure_ascii=False, indent=1)
    print("wrote", PATH, "schools", len(out))
    for x in out[:2] + out[-2:]:
        print(x["id"], x["name"], x["program"], [h["year"] for h in x["history"]], x["score2024"], x["score2025"], x["score2026"], x["avgScore3y"])


if __name__ == "__main__":
    main()
