"""把生成好的图解原图转成网页用的 JPEG（3:2 居中裁切，宽 1200 像素）。

用法：uv run python scripts/weekly/prepare_explainer.py <原图> <成品目录>/explain/<锚点>.jpg
输出供正文 <div class="explain"> 引用。
"""
import sys
from pathlib import Path

from PIL import Image


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB")
    w, h = im.size
    tw, th = (w, round(w * 2 / 3)) if w * 2 / 3 <= h else (round(h * 3 / 2), h)
    im = im.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th))
    im.resize((1200, 800), Image.LANCZOS).save(out, "JPEG", quality=86, optimize=True)
    print(out.name, out.stat().st_size // 1024, "KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
