# -*- coding: utf-8 -*-
"""从 360 图片搜索抓取每所 22408 院校的校园实景照片（缩略图），保存到 frontend/public/schools/。
- 只下载可用图片，记录来源标题，写入 schools.json 的 photo 字段。
- 已存在图片的学校默认跳过，可加 --force 重新抓取。
"""
import json
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "backend-java" / "src" / "main" / "resources" / "data" / "schools.json"
OUT_DIR = ROOT / "frontend" / "public" / "schools"
META_FILE = ROOT / "scripts" / "_school_photos.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://image.so.com/",
}
EXCLUDE_WORDS = ["校徽", "logo", "校标", "地图", "排名", "分数线", "招生简章", "报考", "海报", "矢量", "模板", "图标", "校服", "卡通", "简笔画", "手绘", "壁纸", "头像"]
GOOD_WORDS = ["校园", "风光", "风景", "大门", "校门", "图书馆", "教学楼", "校区", "春", "秋", "夜景", "航拍", "实景", "学生", "学院"]


def score_candidate(item: dict, name: str) -> int:
    title = str(item.get("title") or "")
    if not title:
        return -100
    low = title.lower()
    if any(w in low for w in EXCLUDE_WORDS):
        return -50
    score = 0
    if name in title:
        score += 5
    elif name[:2] in title:
        score += 1
    for w in GOOD_WORDS:
        if w in title:
            score += 2
            break
    url = str(item.get("thumb") or item.get("img") or "")
    if url.startswith("https://"):
        score += 1
    if re.search(r"\.(jpe?g|png|webp)(\?|$)", url, re.I):
        score += 1
    return score


def fetch_candidates(client: httpx.Client, query: str) -> list[dict]:
    url = "https://image.so.com/j"
    params = {"q": query, "sn": 0, "pn": 12}
    for attempt in range(3):
        try:
            r = client.get(url, params=params, headers=HEADERS)
            if r.status_code == 200:
                data = r.json()
                return data.get("list") or []
        except Exception as exc:  # noqa: BLE001
            print("  search retry:", query, type(exc).__name__, str(exc)[:60])
            time.sleep(4 + attempt * 3)
    return []


def download_image(client: httpx.Client, item: dict) -> tuple[bytes, str] | None:
    for key in ("thumb", "img"):
        url = str(item.get(key) or "")
        if not url.startswith("http"):
            continue
        try:
            r = client.get(url, headers=HEADERS, follow_redirects=True)
            if r.status_code != 200:
                continue
            ctype = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
            ext = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(ctype)
            if not ext and r.content[:2] == b"\xff\xd8":
                ext = ".jpg"
            if not ext and r.content[:8] == b"\x89PNG\r\n\x1a\n":
                ext = ".png"
            if not ext or len(r.content) < 5000:
                continue
            return r.content, ext
        except Exception:  # noqa: BLE001
            continue
    return None


def main():
    force = "--force" in sys.argv
    data = json.loads(DATA.read_text(encoding="utf-8"))
    schools = data["schools"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    if META_FILE.exists():
        try:
            meta = json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            meta = {}

    ok = 0
    failed = []
    with httpx.Client(timeout=15.0) as client:
        for idx, s in enumerate(schools):
            sid = s["id"]
            name = s["name"]
            existing = meta.get(sid)
            existing_file = None
            if existing and existing.get("photo"):
                cand = ROOT / "frontend" / "public" / existing["photo"].lstrip("/")
                if cand.exists() and cand.stat().st_size > 5000:
                    existing_file = existing
            if existing_file and not force and s.get("photo") == existing_file["photo"]:
                s["photo"] = existing_file["photo"]
                s["photoSource"] = existing_file.get("source", "")
                ok += 1
                continue

            candidates: list[dict] = []
            for query in (f"{name} 校园 风景", f"{name} 校园"):
                got_list = fetch_candidates(client, query)
                candidates.extend(got_list)
                if sum(1 for c in candidates if score_candidate(c, name) >= 6) >= 2:
                    break
                time.sleep(1.0)
            candidates.sort(key=lambda it: score_candidate(it, name), reverse=True)
            saved = None
            for item in candidates[:6]:
                if score_candidate(item, name) < 2:
                    continue
                got = download_image(client, item)
                if got:
                    content, ext = got
                    fname = f"{sid}{ext}"
                    fpath = OUT_DIR / fname
                    fpath.write_bytes(content)
                    saved = {
                        "photo": f"/schools/{fname}",
                        "source": str(item.get("title") or "360 图片搜索"),
                        "origin": str(item.get("img") or item.get("thumb") or ""),
                    }
                    break
            if saved:
                s["photo"] = saved["photo"]
                s["photoSource"] = saved["source"]
                meta[sid] = saved
                ok += 1
            else:
                failed.append(name)
            if idx % 10 == 0 or saved is None:
                print(f"[{idx + 1}/{len(schools)}] {name} -> {s.get('photo') or 'FAILED'}")
            time.sleep(0.9)

    META_FILE.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    data["meta"]["updatedAt"] = "2026-12-21"
    data["meta"]["photoNote"] = "院校照片通过公开图片搜索抓取并本地缓存，仅用于界面展示，版权归原作者/学校所有。"
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done: {ok}/{len(schools)} photos, failed={failed}")


if __name__ == "__main__":
    main()
