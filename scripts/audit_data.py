# -*- coding: utf-8 -*-
"""全量数据一致性与正确性审查（题目、视频课程、院校、学习路线）。"""
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "backend-java", "src", "main", "resources", "data")


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def main():
    errors, warns = [], []

    # ---------------- papers
    pdata = load("papers.json")
    papers = pdata["papers"]
    ids = collections.Counter()
    stems = collections.Counter()
    year_sub = set()
    for p in papers:
        year_sub.add((p["year"], p["subject"]))
        ids_p = [q["id"] for q in p["questions"]]
        if len(ids_p) != len(set(ids_p)):
            errors.append(f"试卷 {p['id']} 题目 ID 重复")
        for q in p["questions"]:
            ids[q["id"]] += 1
            stems[(p["subject"], re.sub(r"\s+", "", q["stem"]))] += 1
            ex = q.get("explanation") or {}
            for f in ("answer", "approach", "process", "pitfalls"):
                if not str(ex.get(f, "")).strip():
                    errors.append(f"{q['id']} 缺少解析字段 {f}")
            if not q.get("knowledgePoints"):
                errors.append(f"{q['id']} 缺少知识点")
            if q["subject"] != p["subject"] or q.get("paperId") != p["id"]:
                errors.append(f"{q['id']} 科目/试卷归属不一致")
            if q["type"] in ("single", "multi"):
                keys = [o["key"] for o in q.get("options") or []]
                if not keys or any(k not in keys for k in q["answer"]):
                    errors.append(f"{q['id']} 答案不在选项中: {q['answer']}")
                if q["type"] == "single" and len(q["answer"]) != 1:
                    errors.append(f"{q['id']} 单选答案异常")
                if len(keys) != len(set(keys)):
                    errors.append(f"{q['id']} 选项重复")
            if q["type"] == "essay" and not q.get("scorePoints"):
                errors.append(f"{q['id']} 主观题缺少评分要点")
            if q["type"] == "fill" and not str(q.get("answer", "")).strip():
                errors.append(f"{q['id']} 填空题缺少答案")
            if not str(q.get("stem", "")).strip():
                errors.append(f"{q['id']} 题干为空")
            if q["section"] not in [s["name"] for s in p["sections"]]:
                errors.append(f"{q['id']} section 不在试卷 sections 中")
        sec_ids = [i for s in p["sections"] for i in s["questionIds"]]
        if sorted(sec_ids) != sorted(ids_p):
            errors.append(f"试卷 {p['id']} 分节题目覆盖不完整")
        ts = sum(q["score"] for q in p["questions"])
        expect = 150 if p["subject"] in ("math", "408") else 100
        if abs(ts - expect) > 1e-6:
            errors.append(f"试卷 {p['id']} 总分 {ts} != {expect}")
        pids = {x["id"] for x in p.get("passages", [])}
        for q in p["questions"]:
            if q.get("passageId") and q["passageId"] not in pids:
                errors.append(f"{q['id']} 引用了不存在的 passage {q['passageId']}")
        for ps in p.get("passages", []):
            for para in ps.get("paragraphs", []):
                if not para.get("en"):
                    errors.append(f"{p['id']} passage {ps['id']} 存在空段落")
        if p["subject"] == "english":
            nums = [q["number"] for q in p["questions"]]
            if nums != sorted(nums) or len(nums) != 48:
                errors.append(f"{p['id']} 英语二题号/题量异常: {len(nums)}")
    dup_ids = [k for k, v in ids.items() if v > 1]
    if dup_ids:
        errors.append(f"题目 ID 重复: {dup_ids[:5]}")
    dup_stem = [(k, v) for k, v in stems.items() if v > 1]
    if dup_stem:
        warns.append(f"同科目题干重复 {len(dup_stem)} 处（含 408 图示/材料复用题，需人工核对）: {dup_stem[:3]}")

    # 年份覆盖：政治/数学/408 2009—2026（18 届），英语二 2010—2026（17 届）
    for sub, ys in (("408", range(2009, 2027)), ("math", range(2009, 2027)),
                    ("politics", range(2009, 2027)), ("english", range(2010, 2027))):
        for y in ys:
            if (y, sub) not in year_sub:
                errors.append(f"缺少真题: {sub} {y}")
    expected_papers = 18 * 3 + 17
    if len(papers) != expected_papers:
        errors.append(f"真题套数 {len(papers)} != {expected_papers}")

    # ---------------- videos
    vdata = load("videos.json")
    courses = {c["id"]: c for c in vdata["meta"]["biliCourses"]}
    for c in courses.values():
        nums = [p["page"] for p in c["pages"]]
        if not nums or len(nums) != len(set(nums)):
            errors.append(f"课程 {c['id']} 分 P 异常")
        for i, p in enumerate(c["pages"], 1):
            if p.get("lectureNo") != i or not p.get("chapter") or not p.get("part"):
                errors.append(f"课程 {c['id']} 第 {i} 个分 P 目录字段不完整")
        if not c.get("curated") or not c.get("owner") or not c.get("edition"):
            errors.append(f"课程 {c['id']} 缺少精品课/UP 主/版本信息")
    qstems = collections.Counter()
    for v in vdata["videos"]:
        c = courses.get(v.get("biliCourseId"))
        if not c:
            errors.append(f"视频 {v['id']} 没有关联课程")
            continue
        s = v.get("biliStart", -1)
        if not (0 <= s < len(c["pages"])):
            errors.append(f"视频 {v['id']} biliStart 越界")
        else:
            page = c["pages"][s]
            if f"?p={page['page']}" not in v.get("bilibiliUrl", ""):
                errors.append(f"视频 {v['id']} B 站链接与课程分 P 不一致")
        if len(v.get("scenes", [])) != 12:
            errors.append(f"视频 {v['id']} 图文精讲环节数 {len(v.get('scenes', []))} != 12")
        for sc in v.get("scenes", []):
            if not sc.get("title") or not sc.get("bullets") or not sc.get("narration") or not sc.get("tip"):
                errors.append(f"视频 {v['id']} 存在内容不完整的精讲环节")
        if len(v.get("quiz", [])) != 5:
            errors.append(f"视频 {v['id']} 课后练习数量不是 5")
        for q in v.get("quiz", []):
            qstems[q["stem"]] += 1
            keys = [o["key"] for o in q.get("options", [])]
            if q.get("answer") not in keys:
                errors.append(f"视频 {v['id']} 课后题 {q['id']} 答案不在选项中")
            for f in ("answer", "approach", "process", "pitfalls"):
                if not str((q.get("explanation") or {}).get(f, "")).strip():
                    errors.append(f"视频 {v['id']} 课后题 {q['id']} 缺少解析 {f}")
    if any(v > 1 for v in qstems.values()):
        errors.append("课后练习存在跨节重复题目")
    for sub in ("ds", "co", "os", "cn"):
        if not any(v.get("subSubject") == sub for v in vdata["videos"]):
            errors.append(f"408 缺少子课程 {sub}")

    # ---------------- schools
    sdata = load("schools.json")
    names = collections.Counter(s["name"] for s in sdata["schools"])
    if any(v > 1 for v in names.values()):
        errors.append("院校名称重复")
    for s in sdata["schools"]:
        if s.get("program") != "计算机技术（085404）":
            errors.append(f"院校 {s['name']} 专业不是 22408 对应专业")
        if s.get("exam") != "22408":
            errors.append(f"院校 {s['name']} 考试科目不是 22408")
        hist = s.get("history", [])
        if [h["year"] for h in hist] != [2024, 2025, 2026]:
            errors.append(f"院校 {s['name']} 未完整展示近三年 2024—2026")
        for h in hist:
            if h["score"] < h["politics"] + h["english"] + h["math"] + h["major"]:
                errors.append(f"院校 {s['name']} {h['year']} 总分低于单科线之和")
        if s.get("score2024") != hist[0]["score"] or s.get("score2025") != hist[1]["score"] or s.get("score2026") != hist[2]["score"]:
            errors.append(f"院校 {s['name']} 三年分数不一致")
        if s.get("avgScore3y") != round(sum(h["score"] for h in hist) / 3):
            errors.append(f"院校 {s['name']} 三年均值计算错误")
        if "平均复试线" not in s.get("dataNote", ""):
            errors.append(f"院校 {s['name']} 缺少平均复试线口径说明")

    # ---------------- routes
    rdata = load("routes.json")
    rid = {t["id"] for t in rdata["tracks"]}
    if not rid:
        errors.append("学习路线为空")

    print(f"papers={len(papers)} questions={sum(len(p['questions']) for p in papers)} "
          f"videos={len(vdata['videos'])} courses={len(courses)} schools={len(sdata['schools'])} tracks={len(rid)}")
    print(f"errors={len(errors)} warnings={len(warns)}")
    for e in errors[:40]:
        print("  [ERROR]", e)
    for w in warns[:10]:
        print("  [WARN]", w)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
