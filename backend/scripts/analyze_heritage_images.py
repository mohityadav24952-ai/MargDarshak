"""Inspect every heritage photo and record quality + crop hints in data/seeds/heritage_sites.json (D-015).

For each image the 500 px Commons preview is downloaded (cached in data/raw/heritage/previews/) and measured:
  - brightness (mean luminance 0–1) and contrast (RMS, 0–1);
  - sharpness: variance of an edge-filtered greyscale image (low = blurry or flat);
  - focal point: centroid of edge energy (architecture), used as CSS object-position for the mobile crop;
  - tone: a mild brightness/contrast correction (clamped to ±8 %) for under/over-exposed photos.
Photos that are too dark, too bright, too flat or too blurry get usable=false and are never shown as backdrops.
This does not prove a photo shows its monument (the file comes from the monument's Wikidata image or its
Commons category); that is spot-checked by hand and recorded in docs/MONUMENT_IMAGE_PROCESSING.md.

Usage: uv run --with pillow python scripts/analyze_heritage_images.py
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seeds" / "heritage_sites.json"
CACHE = ROOT / "data" / "raw" / "heritage" / "previews"
UA = "MargDarshak/0.1 (portfolio travel planner; offline one-off heritage image check)"

MIN_SHARPNESS = 120.0
MIN_BRIGHT, MAX_BRIGHT = 0.16, 0.86
MIN_CONTRAST = 0.10


def measure(data: bytes) -> dict:
    from PIL import Image, ImageFilter, ImageStat  # noqa: PLC0415 — build-time only

    img = Image.open(io.BytesIO(data)).convert("L")
    img.thumbnail((320, 320))
    stat = ImageStat.Stat(img)
    bright = stat.mean[0] / 255
    contrast = stat.stddev[0] / 255
    edges = img.filter(ImageFilter.FIND_EDGES)
    sharp = ImageStat.Stat(edges).var[0]
    # Edge-energy centroid on a coarse grid, ignoring a 4 % border (filter artefacts).
    small = edges.resize((48, 32))
    w, h = small.size
    px = small.load()
    tot = sx = sy = 0.0
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            v = float(px[x, y]) ** 2
            tot += v
            sx += v * x
            sy += v * y
    fx, fy = (sx / tot / (w - 1), sy / tot / (h - 1)) if tot else (0.5, 0.5)
    tone_b = min(1.08, max(0.94, 0.48 / bright)) if bright < 0.38 or bright > 0.7 else 1.0
    tone_c = 1.06 if contrast < 0.16 else 1.0
    usable = sharp >= MIN_SHARPNESS and MIN_BRIGHT <= bright <= MAX_BRIGHT and contrast >= MIN_CONTRAST
    return {
        "brightness": round(bright, 3),
        "contrast": round(contrast, 3),
        "sharpness": round(sharp, 1),
        "focal": [round(min(0.85, max(0.15, fx)), 2), round(min(0.8, max(0.2, fy)), 2)],
        "tone": {"brightness": round(tone_b, 2), "contrast": tone_c},
        "usable": usable,
    }


def fetch(client, url: str) -> bytes | None:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".jpg")
    if path.exists():
        return path.read_bytes()
    for attempt in range(5):
        try:
            r = client.get(url)
        except Exception:  # noqa: BLE001 — DNS/connect hiccup: back off and retry
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            ra = r.headers.get("Retry-After", "")
            time.sleep(
                min(int(ra), 120) if ra.isdigit() else 10 * (attempt + 1)
            )  # cap: a stalled run helps no one
            continue
        if r.status_code != 200:
            return None
        path.write_bytes(r.content)
        time.sleep(1.5)  # polite pacing: Commons rate-limits bursts of thumbnail requests
        return r.content
    return None


def main() -> None:
    import httpx

    doc = json.loads(SEED.read_text(encoding="utf-8"))
    images = [i for s in doc["sites"] for i in s["images"]]
    done = failed = deferred = streak = 0
    with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=True) as client:
        for n, img in enumerate(images, start=1):
            if "quality" in img:
                done += 1
                continue
            data = fetch(client, img["preview_url"])
            if data is None:
                # Rate limit or outage is not a property of the photo: leave it unanalysed (retried next run).
                deferred += 1
                streak += 1
                if streak >= 8:
                    print(
                        f"  stopping: {streak} fetches in a row failed (rate-limited?); rerun later to resume"
                    )
                    break
                continue
            streak = 0
            try:
                img["quality"] = measure(data)
            except Exception as e:  # noqa: BLE001 — a corrupt/unreadable file is a property of the photo
                img["quality"] = {"usable": False, "error": type(e).__name__}
                failed += 1
            done += 1
            if n % 100 == 0:
                SEED.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {n}/{len(images)}", flush=True)
    usable = sum(1 for i in images if i.get("quality", {}).get("usable"))
    hero_usable = sum(1 for i in images if i.get("quality", {}).get("usable") and i["hero_suitable"])
    done = sum(1 for i in images if "quality" in i)
    failed = sum(1 for i in images if (i.get("quality") or {}).get("error"))
    doc["stats"]["images_analyzed"] = done
    doc["stats"]["images_usable"] = usable
    doc["stats"]["images_hero_usable"] = hero_usable
    doc["stats"]["images_rejected_quality"] = done - usable - failed
    doc["stats"]["images_unavailable"] = failed
    doc["stats"]["images_not_yet_analyzed"] = sum(1 for i in images if "quality" not in i)
    doc["stats"]["sites_with_usable_hero"] = sum(
        1
        for s in doc["sites"]
        if any(i.get("quality", {}).get("usable") and i["hero_suitable"] for i in s["images"])
    )
    SEED.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        {k: v for k, v in doc["stats"].items() if k.startswith(("images_", "sites_"))}, "deferred:", deferred
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
