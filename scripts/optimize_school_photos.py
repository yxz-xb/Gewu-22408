# -*- coding: utf-8 -*-
"""把院校照片压缩转换为 WebP 并更新 schools.json 的 photo 路径。"""
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "frontend" / "public" / "schools"
DATA = ROOT / "backend-java" / "src" / "main" / "resources" / "data" / "schools.json"


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    total_before = total_after = 0
    for s in data["schools"]:
        photo = s.get("photo") or ""
        if not photo:
            continue
        src = DIR / Path(photo).name
        if not src.exists():
            # 已是 webp 或查找同名其它后缀
            cands = [p for p in DIR.glob(s["id"] + ".*") if p.is_file()]
            if not cands:
                continue
            src = cands[0]
        if src.suffix.lower() == ".webp":
            s["photo"] = f"/schools/{src.name}"
            continue
        before = src.stat().st_size
        total_before += before
        dst = DIR / f"{s['id']}.webp"
        with Image.open(src) as im:
            im = im.convert("RGB")
            max_w = 960
            if im.width > max_w:
                im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
            im.save(dst, "WEBP", quality=78, method=6)
        after = dst.stat().st_size
        total_after += after
        if src.resolve() != dst.resolve():
            src.unlink()
        s["photo"] = f"/schools/{dst.name}"
    data["meta"]["updatedAt"] = "2026-12-21"
    data["meta"]["photoNote"] = "院校照片通过公开图片搜索抓取并压缩为 WebP 本地展示，仅作界面示意，版权归原作者/学校所有。"
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"optimized: {total_before/1024/1024:.1f}MB -> {total_after/1024/1024:.1f}MB, files={len(list(DIR.glob('*.webp')))}")


if __name__ == "__main__":
    main()
