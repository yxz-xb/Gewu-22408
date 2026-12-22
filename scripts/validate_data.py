# -*- coding: utf-8 -*-
"""校验内容数据文件的结构与关键统计，供 CI / 上线前检查。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "backend-java" / "src" / "main" / "resources" / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def main():
    schools = load("schools.json")
    routes = load("routes.json")
    videos = load("videos.json")
    papers = load("papers.json")

    s_items = schools["schools"]
    assert len(s_items) == 82, f"schools count {len(s_items)}"
    assert all(s.get("id") and s.get("name") and s.get("exam") == "22408" for s in s_items)
    photos = [s for s in s_items if s.get("photo")]
    assert len(photos) == 82 and all(s["photo"].endswith(".webp") for s in photos), "school photos incomplete"
    for s in s_items:
        photo = ROOT / "frontend" / "public" / s["photo"].lstrip("/")
        assert photo.exists() and photo.stat().st_size > 2000, f"missing photo {photo}"

    tracks = routes["tracks"]
    assert len(tracks) == 7, f"tracks count {len(tracks)}"
    for t in tracks:
        assert len(t.get("stages") or []) >= 4, f"stage missing {t.get('id')}"
        for st in t["stages"]:
            assert len(st.get("syllabus") or []) >= 1, f"syllabus missing {t.get('id')}/{st.get('name')}"

    vids = videos["videos"]
    courses = videos["meta"]["biliCourses"]
    course_ids = {c.get("id") for c in courses}
    assert len(courses) >= 11
    for c in courses:
        assert len(c.get("chapters") or []) >= 1, f"chapters missing {c.get('id')}"
    assert len(vids) == 20, f"videos count {len(vids)}"
    for v in vids:
        assert len(v.get("scenes") or []) >= 8, f"scenes missing {v.get('id')}"
        assert len(v.get("quiz") or []) >= 1, f"quiz missing {v.get('id')}"
        assert v.get("biliCourseId") in course_ids, f"course ref missing {v.get('id')}"

    ps = papers["papers"]
    assert len(ps) >= 71, f"papers count {len(ps)}"
    total_q = sum(len(p.get("questions") or []) for p in ps)
    assert total_q >= 2700, f"questions count {total_q}"
    for p in ps:
        assert p.get("id") and p.get("title") and p.get("questions"), f"bad paper {p.get('id')}"

    print(f"DATA_OK schools={len(s_items)} routes={len(tracks)} videos={len(vids)} courses={len(courses)} papers={len(ps)} questions={total_q}")


if __name__ == "__main__":
    main()
