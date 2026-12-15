"""사진에 'Plus Ultra' 워터마크 찍기.
원본은 tools/src/img-orig/kumamoto/ 에 두고, 찍은 사진을 travel/kumamoto/img/ 에 써요.
처음 실행할 때 원본 폴더가 비어 있으면 지금 사진을 원본으로 옮겨 둬요.
"""
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ORIG = ROOT / "tools/src/img-orig/kumamoto"
OUT = ROOT / "travel/kumamoto/img"


def stamp(src, dst):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    big = max(14, int(min(w, h) * 0.045))
    small = max(10, int(big * 0.5))
    f1 = ImageFont.load_default(size=big)
    f2 = ImageFont.load_default(size=small)
    t1, t2 = "Plus Ultra", "darinarionrion-cpu.github.io"
    d = ImageDraw.Draw(im, "RGBA")
    b1 = d.textbbox((0, 0), t1, font=f1)
    b2 = d.textbbox((0, 0), t2, font=f2)
    pad = int(big * 0.6)
    x1 = w - pad - (b1[2] - b1[0])
    x2 = w - pad - (b2[2] - b2[0])
    y2 = h - pad - (b2[3] - b2[1])
    y1 = y2 - int(small * 0.4) - (b1[3] - b1[1]) - b1[1]
    for x, y, t, f in ((x1, y1, t1, f1), (x2, y2 - b2[1], t2, f2)):
        d.text((x + 2, y + 2), t, font=f, fill=(0, 0, 0, 110))
        d.text((x, y), t, font=f, fill=(255, 255, 255, 200))
    im.save(dst, quality=86)


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    if not any(ORIG.iterdir()):
        for p in OUT.glob("*.jpg"):
            shutil.copy2(p, ORIG / p.name)
    n = 0
    for p in sorted(ORIG.glob("*.jpg")):
        stamp(p, OUT / p.name)
        n += 1
    print(f"워터마크 {n}장")


if __name__ == "__main__":
    main()
