"""Procedural cloud banks for the home hero (D-023). Original artwork generated here, no third-party imagery.
Each bank is a few hundred soft billows, warm-lit on top and blue-grey underneath, composited back to front.
Run from frontend/: uv run --no-project --with pillow python -I scripts/make-clouds.py public/scenery"""
import random, sys
from PIL import Image, ImageDraw, ImageFilter

TOP, BELLY = (248, 228, 198), (70, 86, 120)

def puff(r):
    """One billow: soft-edged disc, lit from above."""
    s = int(r * 2.6)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse((s * 0.2, s * 0.2, s * 0.8, s * 0.8), fill=235)
    mask = mask.filter(ImageFilter.GaussianBlur(r * 0.22))
    grad = Image.linear_gradient("L").resize((s, s))
    grad = grad.point(lambda v: min(255, int(max(0, v - 70) * 1.6)))  # top ~40% fully lit
    col = Image.composite(Image.new("RGB", (s, s), BELLY), Image.new("RGB", (s, s), TOP), grad).convert("RGBA")
    col.putalpha(mask)
    return col

def bank(w, h, seed, count):
    random.seed(seed)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    base = h * 0.78
    items = []
    for _ in range(count):
        x = random.uniform(0.04, 0.96) * w
        hump = max(0.15, 1 - abs(x / w - 0.5) * 1.7)
        r = random.uniform(0.06, 0.15) * h * (0.7 + hump)
        y = base - random.uniform(0.0, 0.42) * h * hump
        items.append((y, x, r))
    for y, x, r in sorted(items, key=lambda t: -t[0] + random.uniform(-8, 8)):  # lower (behind) first
        p = puff(r)
        out.alpha_composite(p, (int(x - p.width / 2), int(y - p.height / 2)))
    # dissolve the flat underside into haze
    fade = Image.linear_gradient("L").resize((w, h)).point(lambda v: 255 if v < 170 else max(0, 255 - (v - 170) * 3))
    a = out.getchannel("A")
    out.putalpha(Image.composite(a, Image.new("L", (w, h), 0), fade))
    return out.filter(ImageFilter.GaussianBlur(1.2))

dest = sys.argv[1]
for name, (w, h, seed, n) in {"cloud-bank-a": (1400, 420, 11, 170), "cloud-bank-b": (1100, 360, 29, 120)}.items():
    bank(w, h, seed, n).save(f"{dest}/{name}.webp", "WEBP", quality=80, method=6)
    print("saved", name)
