# -*- coding: utf-8 -*-
"""合并并规范化视频种子数据，输出 backend-java/src/main/resources/data/videos.json。"""
import json
from pathlib import Path

from data_videos_408 import VIDEOS_408
from data_videos_public import VIDEOS_PUBLIC

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend-java" / "src" / "main" / "resources" / "data" / "videos.json"
ROUTES = ROOT / "backend-java" / "src" / "main" / "resources" / "data" / "routes.json"

SUBJECT_NAMES = {
    "408": "408 计算机学科专业基础",
    "math": "数学二",
    "english": "英语二",
    "politics": "思想政治理论",
}
SUB_SUBJECT_NAMES = {
    "ds": "数据结构", "co": "计算机组成原理", "os": "操作系统", "cn": "计算机网络",
    "calculus": "高等数学", "linear": "线性代数",
    "reading": "阅读理解", "grammar": "语法与长难句", "writing": "写作",
    "marxism": "马克思主义基本原理", "history": "中国近现代史纲要",
}


def normalize(video, order):
    v = dict(video)
    v["order"] = order
    v["subjectName"] = SUBJECT_NAMES[v["subject"]]
    v["subSubjectName"] = SUB_SUBJECT_NAMES.get(v.get("subSubject", ""), "")
    v["durationLabel"] = f"{v['durationMin']} 分钟"
    v["lessonCount"] = len(v.get("scenes", []))
    quiz = []
    for q in v.get("quiz", []):
        qq = dict(q)
        opts = []
        for i, text in enumerate(qq.get("options", [])):
            if isinstance(text, dict):
                opts.append(text)
            else:
                opts.append({"key": chr(ord("A") + i), "text": text})
        qq["options"] = opts
        quiz.append(qq)
    v["quiz"] = quiz
    # 校验
    assert 2 <= len(v["scenes"]) <= 6, f"{v['id']} scenes"
    assert 2 <= len(quiz) <= 3, f"{v['id']} quiz count"
    for q in quiz:
        assert q["answer"] in {o["key"] for o in q["options"]}, f"{v['id']} answer invalid"
        for field in ("approach", "process", "pitfalls"):
            assert q["explanation"].get(field), f"{q['id']} missing explanation.{field}"
    return v


videos = [normalize(v, i + 1) for i, v in enumerate(VIDEOS_408 + VIDEOS_PUBLIC)]
ids = {v["id"] for v in videos}
assert len(ids) == len(videos), "duplicate video id"

# 校验 routes 中引用的 videoId 均存在
routes = json.loads(ROUTES.read_text(encoding="utf-8"))
missing = []
for track in routes["tracks"]:
    for stage in track["stages"]:
        for node in stage["nodes"]:
            for vid in node.get("videoIds", []):
                if vid not in ids:
                    missing.append((track["id"], node["id"], vid))
if missing:
    raise SystemExit(f"routes 引用了不存在的视频: {missing}")

payload = {
    "meta": {
        "title": "22408 精讲视频库",
        "updatedAt": "2026-12-16",
        "note": "视频为内置 AI 互动精讲微课（分镜 + 字幕 + 课后题），每节课附带对应名师的 B 站检索链接，便于延伸学习。",
    },
    "videos": videos,
}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"videos: {len(videos)}, quiz questions: {sum(len(v['quiz']) for v in videos)}, scenes: {sum(len(v['scenes']) for v in videos)}")
print("wrote", OUT)
