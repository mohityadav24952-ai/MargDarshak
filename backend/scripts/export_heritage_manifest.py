"""Write the monument image manifest (one row per photo, with attribution) and print the real counts.

Output: data/seeds/heritage_image_manifest.csv (committed; regenerate after build/analysis).
Run: uv run python scripts/export_heritage_manifest.py
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seeds" / "heritage_sites.json"
OUT = ROOT / "data" / "seeds" / "heritage_image_manifest.csv"
FIELDS = [
    "site_id",
    "site_name",
    "district",
    "state",
    "role",
    "file_title",
    "author",
    "license",
    "license_url",
    "source_page",
    "width",
    "height",
    "hero_suitable",
    "analyzed",
    "usable",
    "focal_x",
    "focal_y",
]


def main() -> None:
    doc = json.loads(SEED.read_text(encoding="utf-8"))
    rows, stats = [], Counter()
    for s in doc["sites"]:
        usable_hero = False
        for i in s["images"]:
            q = i.get("quality")
            stats["photos"] += 1
            stats["analyzed"] += q is not None
            stats["usable"] += bool(q and q.get("usable"))
            stats["rejected"] += bool(q and not q.get("usable"))
            usable_hero |= bool(i.get("hero_suitable") and (q or {}).get("usable", q is None))
            rows.append(
                {
                    "site_id": s["id"],
                    "site_name": s["name"],
                    "district": s["district"],
                    "state": s["state"],
                    "role": i.get("role", ""),
                    "file_title": i["file_title"],
                    "author": i["author"],
                    "license": i["license"],
                    "license_url": i.get("license_url") or "",
                    "source_page": i["source_page"],
                    "width": i["width"],
                    "height": i["height"],
                    "hero_suitable": i["hero_suitable"],
                    "analyzed": q is not None,
                    "usable": "" if q is None else q.get("usable"),
                    "focal_x": "" if not q else q["focal"][0],
                    "focal_y": "" if not q else q["focal"][1],
                }
            )
        stats["sites"] += 1
        stats["sites_with_photo"] += bool(s["images"])
        stats["sites_backdrop_eligible"] += usable_hero
        stats["sites_2plus_photos"] += len(s["images"]) >= 2
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    lic = Counter(r["license"] for r in rows)
    print(json.dumps({**stats, "top_licences": lic.most_common(6)}, indent=1))
    print(f"wrote {OUT.relative_to(ROOT)} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
