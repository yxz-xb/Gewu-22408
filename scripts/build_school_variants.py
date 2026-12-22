# -*- coding: utf-8 -*-
"""为院校照片生成 480w 响应式变体（WebP），供前端 srcset 使用。

用法：python scripts/build_school_variants.py
输出：frontend/public/schools/<id>-480.webp（原 960w 文件保持不变）
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "frontend" / "public" / "schools"


def main() -> None:
    originals = sorted(p for p in DIR.glob("*.webp") if not p.stem.endswith("-480"))
    before = after = 0
    for src in originals:
        dst = src.with_name(f"{src.stem}-480.webp")
        with Image.open(src) as im:
            im = im.convert("RGB")
            target_w = min(480, im.width)
            if im.width > target_w:
                im = im.resize((target_w, round(im.height * target_w / im.width)), Image.LANCZOS)
            im.save(dst, "WEBP", quality=72, method=6)
        before += src.stat().st_size
        after += dst.stat().st_size
    print(f"variants={len(originals)} original={before/1024/1024:.2f}MB variant={after/1024/1024:.2f}MB")


if __name__ == "__main__":
    main()
