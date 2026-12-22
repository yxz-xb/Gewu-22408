# -*- coding: utf-8 -*-
"""v2 数据整理：
1. 院校库仅保留 22408 院校（移除 11408 对照院校，如杭州电子科技大学）。
2. 为每门 B 站课程生成完整章节列表（从第一章到最后一章，含课程导学/每章首讲页码）。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "backend-java" / "src" / "main" / "resources" / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def dump(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare_schools():
    data = load("schools.json")
    schools = [s for s in data["schools"] if (s.get("exam") or "22408") == "22408"]
    for s in schools:
        s["exam"] = "22408"
        s["intro"] = (s.get("intro") or "").replace("11408", "22408")
        s["dataNote"] = (s.get("dataNote") or "").replace("11408", "22408")
        s["tags"] = [t for t in s.get("tags", []) if "11408" not in t]
        if "22408" not in s["tags"]:
            s["tags"].insert(0, "22408")
    data["schools"] = schools
    data["meta"].update({
        "title": "22408 院校择校库（近三年平均复试线）",
        "updatedAt": "2026-12-21",
        "exam": "22408",
        "examCodes": {"22408": len(schools)},
        "schools": len(schools),
        "note": "院校库仅收录 22408（101 政治 + 204 英语二 + 302 数学二 + 408 计算机学科专业基础）组合的院校，共 %d 所。分数线为演示性整理数据，仅供择校参考，请以各院校研招网最新招生目录为准。" % len(schools),
    })
    dump("schools.json", data)
    print("schools:", len(schools))


def derive_chapter(part: str) -> str | None:
    raw = re.sub(r"^【[^】]*】\s*", "", (part or "").strip())
    m = re.match(r"^(第[一二三四五六七八九十百]+章)\s*(.*)$", raw)
    if m:
        rest = m.group(2).strip()
        name = re.split(r"[\s，,、·（(：:]", rest)[0][:10] if rest else ""
        return f"{m.group(1)} {name}".strip() if name else m.group(1)
    m = re.match(r"^(第\s*\d+\s*讲)\s*[·\-—]?\s*(.*)$", raw)
    if m:
        num = re.sub(r"\s+", "", m.group(1))
        rest = m.group(2).strip()
        name = re.split(r"[·（(]", rest)[0][:24].strip() if rest else ""
        return f"{num} {name}".strip() if name else num
    return None


def build_chapters(course: dict) -> list[dict]:
    pages = course.get("pages") or []
    if not pages:
        return []
    real = []
    for p in pages:
        ch = (p.get("chapter") or "").strip()
        if ch and ch != "课程目录" and ch not in real:
            real.append(ch)

    assigned: list[str] = []
    made: list[str] = []
    if not real:
        # 无章节字段的课程：从讲次标题中解析「第X章 / 第X讲」；同一「第X章」合并（含字幕版重复章节）
        base_map: dict[str, str] = {}
        for p in pages:
            ch = derive_chapter(p.get("part") or "")
            if not ch:
                ch = made[-1] if made else "课程导学"
            else:
                bm = re.match(r"^(第[一二三四五六七八九十百]+章|第\s*\d+\s*讲)", ch)
                key = re.sub(r"\s+", "", bm.group(1)) if bm else ch
                key = re.sub(r"^第(\d+)讲$", r"第\1讲", key)
                if key in base_map:
                    ch = base_map[key]
                else:
                    base_map[key] = ch
            assigned.append(ch)
            if ch not in made:
                made.append(ch)
    else:
        seen_real = False
        for i, p in enumerate(pages):
            ch = (p.get("chapter") or "").strip()
            if ch and ch != "课程目录":
                seen_real = True
                assigned.append(ch)
                continue
            part = p.get("part") or ""
            matched = None
            for rch in real:
                kw = re.sub(r"^第[一二三四五六七八九十\d]+章\s*", "", rch).strip()
                if not kw:
                    continue
                keys = [kw, kw[:4], kw[:2]]
                if any(k and k in part for k in keys):
                    matched = rch
                    break
            if matched:
                assigned.append(matched)
            elif not seen_real:
                assigned.append("课程导学")
            else:
                prev = next((a for a in reversed(assigned) if a != "课程导学"), None)
                assigned.append(prev or "课程导学")

    buckets: dict[str, dict] = {}
    order: list[str] = []
    for idx, (p, ch) in enumerate(zip(pages, assigned)):
        if ch not in buckets:
            buckets[ch] = {
                "title": ch,
                "firstIndex": idx,
                "firstPage": p.get("page"),
                "pageFrom": p.get("page"),
                "pageTo": p.get("page"),
                "lectureCount": 0,
                "firstPart": p.get("part") or "",
                "pages": [],
            }
            order.append(ch)
        b = buckets[ch]
        b["pageTo"] = p.get("page")
        b["lectureCount"] += 1
        b["pages"].append({"page": p.get("page"), "part": p.get("part") or "", "duration": p.get("duration") or 0})
    return [buckets[ch] for ch in order]


def prepare_videos():
    data = load("videos.json")
    for course in data["meta"].get("biliCourses", []):
        course["chapters"] = build_chapters(course)
    data["meta"]["updatedAt"] = "2026-12-21"
    data["meta"]["chapterMode"] = "full"
    dump("videos.json", data)
    for c in data["meta"]["biliCourses"]:
        print(f"  {c['id']:8} {c['title'][:18]:20} chapters={len(c['chapters'])} first={c['chapters'][0]['title'][:20] if c['chapters'] else '-'} last={c['chapters'][-1]['title'][:20] if c['chapters'] else '-'}")


if __name__ == "__main__":
    prepare_schools()
    prepare_videos()
