# -*- coding: utf-8 -*-
"""合并并校验四科真题种子数据，输出 backend-java/src/main/resources/data/papers.json。"""
import json
import re
from pathlib import Path

from data_papers_408 import PAPERS as P408
from data_papers_math import PAPERS as PMATH
from data_papers_english import PAPERS as PENG
from data_papers_politics import PAPERS as PPOL

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend-java" / "src" / "main" / "resources" / "data"
OUT = DATA / "papers.json"

videos = json.loads((DATA / "videos.json").read_text(encoding="utf-8"))["videos"]
video_ids = {v["id"] for v in videos}

SUBJECT_ORDER = ["politics", "english", "math", "408"]


def normalize_options(options):
    out = []
    for i, opt in enumerate(options):
        if isinstance(opt, dict):
            out.append(opt)
        else:
            out.append({"key": chr(ord("A") + i), "text": opt})
    return out


all_papers = P408 + PENG + PMATH + PPOL
all_papers.sort(key=lambda p: (-p["year"], SUBJECT_ORDER.index(p["subject"])))

all_qids = set()
errors = []
for p in all_papers:
    pid = p["id"]
    qids = [q["id"] for q in p["questions"]]
    # 章节题目 ID 完整性
    section_ids = [qid for s in p["sections"] for qid in s["questionIds"]]
    if section_ids != qids:
        errors.append(f"{pid}: sections {section_ids} != questions {qids}")
    passage_ids = {ps["id"] for ps in p.get("passages", [])}
    for ps in p.get("passages", []):
        full_text = " ".join(par["en"] for par in ps["paragraphs"]).lower()
        for w in ps.get("vocab", {}):
            if not re.search(r"(?<![a-z])" + re.escape(w.lower()) + r"(?![a-z])", full_text):
                errors.append(f"{pid}: vocab '{w}' not found in passage {ps['id']}")
    for q in p["questions"]:
        qid = q["id"]
        if qid in all_qids:
            errors.append(f"duplicate question id {qid}")
        all_qids.add(qid)
        q["paperId"] = pid
        if q.get("options"):
            q["options"] = normalize_options(q["options"])
        keys = {o["key"] for o in q.get("options", [])}
        if q["type"] in ("single", "multi"):
            if not keys:
                errors.append(f"{qid}: no options")
            if q["type"] == "single" and (len(q["answer"]) != 1 or q["answer"] not in keys):
                errors.append(f"{qid}: invalid single answer {q['answer']} keys {keys}")
            if q["type"] == "multi":
                if not q["answer"] or any(ch not in keys for ch in q["answer"]):
                    errors.append(f"{qid}: invalid multi answer {q['answer']} keys {keys}")
                if len(q["answer"]) < 2:
                    errors.append(f"{qid}: multi answer should have >=2 letters")
        if q["type"] == "fill":
            if not q.get("acceptedAnswers"):
                errors.append(f"{qid}: fill missing acceptedAnswers")
        if q["type"] == "essay":
            if not q.get("scorePoints"):
                errors.append(f"{qid}: essay missing scorePoints")
        for field in ("approach", "process", "pitfalls"):
            if not q["explanation"].get(field):
                errors.append(f"{qid}: missing explanation.{field}")
        # 为政治题目补充配套精讲视频（按模块映射）
        if q["subject"] == "politics" and not q.get("videoId"):
            kp_text = " ".join(q.get("knowledgePoints", []))
            if "剩余价值" in kp_text or "资本循环" in kp_text:
                q["videoId"] = "v-pol-02"
            elif "史纲" in q.get("module", "") or "近现代史" in q.get("module", "") or "五四" in kp_text or "南昌起义" in kp_text or "延安整风" in kp_text:
                q["videoId"] = "v-pol-03"
            elif "马克思主义" in q.get("module", ""):
                q["videoId"] = "v-pol-01"
        if q.get("videoId") and q["videoId"] not in video_ids:
            errors.append(f"{qid}: unknown videoId {q['videoId']}")
        if q.get("passageId") and q["passageId"] not in passage_ids:
            errors.append(f"{qid}: unknown passageId {q['passageId']}")

if errors:
    print("VALIDATION ERRORS:")
    for e in errors:
        print(" -", e)
    raise SystemExit(1)

payload = {
    "meta": {
        "title": "22408 历年真题精编",
        "updatedAt": "2026-12-16",
        "years": sorted({p["year"] for p in all_papers}, reverse=True),
        "note": "真题为贴合考纲与历年考点的精编教研题，用于完整展示计时、判分与 AI 解析流程，并非官方原卷逐字收录。",
    },
    "papers": all_papers,
}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

from collections import Counter
cnt = Counter(p["subject"] for p in all_papers)
qcnt = Counter(q["subject"] for p in all_papers for q in p["questions"])
print("papers:", len(all_papers), dict(cnt))
print("questions:", len(all_qids), dict(qcnt))
print("passages:", sum(len(p.get("passages", [])) for p in all_papers))
print("wrote", OUT)
