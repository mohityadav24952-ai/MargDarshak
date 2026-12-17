"""Builds the Cinematic home background (D-040) from the user's reference design
prompts/UI3/"MargDarshak_ Discover India's Golden Routes.png" (1505x1045).

Keeps the artwork below the header strip (y >= 130) and erases every baked-in UI element that the page draws for
real (look switch, eyebrow, headline, subtitle, quick routes, planner) with a heavily blurred, darkened copy of the
same picture under a feathered mask, so no text appears twice. Writes 1505 px and 960 px WebP files.
Run: python frontend/scripts/build_hero_golden.py  (needs Pillow)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SRC = next((ROOT / "prompts" / "UI3").glob("MargDarshak_ Discover India*Golden Routes.png"))
OUT = ROOT / "frontend" / "public" / "scenery"
TOP = 130  # below the reference's header and mode notice

# Boxes in reference pixels (x0, y0, x1, y1) of UI drawn by the real page.
UI_BOXES = [
    (1170, 135, 1440, 200),  # look switch
    (55, 300, 770, 630),     # eyebrow, headline, underline, subtitle
    (55, 650, 750, 720),     # quick routes
    (50, 750, 1455, 975),    # planner card
]

img = Image.open(SRC).convert("RGB")
w, h = img.size
soft = ImageEnhance.Brightness(img.filter(ImageFilter.GaussianBlur(70))).enhance(0.6)
mask = Image.new("L", (w, h), 0)
d = ImageDraw.Draw(mask)
PAD = 34  # grow each box so the feathered edge falls outside the text
for x0, y0, x1, y1 in UI_BOXES:
    d.rounded_rectangle((x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD), radius=48, fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(14))
clean = Image.composite(soft, img, mask).crop((0, TOP, w, h))
clean.save(OUT / "hero-golden-routes.webp", "WEBP", quality=84, method=6)
small = clean.resize((960, round(clean.height * 960 / w)), Image.LANCZOS)
small.save(OUT / "hero-golden-routes-960.webp", "WEBP", quality=82, method=6)
print(clean.size, small.size)
