"""Build frontend/lib/cityPhotos.json (D-039): one deterministic, licensed photo per covered city for journey cards.

Source: backend/data/seeds/heritage_sites.json (Wikimedia Commons photos, verified author and licence) and
backend/data/seeds/cities.csv. For each city the best-scoring site within 60 km is the city's own photo; failing
that, the best within 200 km, labelled "Near <city>" with its distance. Cities with neither get no entry; the card
then shows MargDarshak's own illustration. Run: python frontend/scripts/build_city_photos.py
"""
import csv
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITES = json.loads((ROOT / "backend/data/seeds/heritage_sites.json").read_text(encoding="utf-8"))["sites"]
OUT = ROOT / "frontend/lib/cityPhotos.json"


def km(a, b):
    r = 6371.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def usable(images):
    ok = [i for i in images if i.get("verified") and i.get("author") and i.get("license") and (i.get("quality") or {}).get("usable", True)]
    return [i for i in ok if i.get("hero_suitable") and i.get("width", 0) > i.get("height", 0)]


def quality(p):
    q = p.get("quality") or {}
    res = min(1.0, p.get("width", 0) / 3000) ** 0.5
    sharp = min(1.0, (q.get("sharpness") or 400) / 800) ** 0.5
    return (1.25 if p.get("role") == "wikidata_main" else 1.0) * (0.6 + 0.4 * res) * (0.7 + 0.3 * sharp)


def best(city, limit):
    c = (float(city["lat"]), float(city["lon"]))
    cands = []
    for s in SITES:
        d = km(c, (s["lat"], s["lon"]))
        if d > limit:
            continue
        for img in usable(s.get("images", [])):
            score = quality(img) / (1 + (s.get("prominence_rank") or 300) / 75) / (1 + d / 80)
            cands.append((score, s["id"], d, s, img))
    if not cands:
        return None
    cands.sort(key=lambda x: (-x[0], x[1]))
    return cands[0]


out = {}
with open(ROOT / "backend/data/seeds/cities.csv", encoding="utf-8") as f:
    for city in csv.DictReader(f):
        tier, hit = "city", best(city, 60)
        if not hit:
            tier, hit = "nearby", best(city, 200)
        if not hit:
            continue
        _, _, d, s, img = hit
        prev = re.sub(r"\?.*$", "", img["preview_url"]).replace("https://thumb.wikimedia.org/", "https://upload.wikimedia.org/")
        out[city["id"]] = {
            "name": city["name"],
            "src": prev,
            "srcSet": f"{prev} 500w, {prev.replace('/500px-', '/960px-')} 960w",
            "alt": f"{s['name']}, {s.get('district') or s.get('state') or ''}".strip(", "),
            "site": s["name"],
            "tier": tier,
            "km": round(d),
            "credit": {"author": img["author"], "license": img["license"], "source": img["source_page"]},
        }
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
print(len(out), "cities with a photo;", sum(1 for v in out.values() if v["tier"] == "city"), "own-city")
