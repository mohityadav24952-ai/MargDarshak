"""Write frontend/e2e/fixtures/backdrops.json from the real seed + selection engine (no DB, no network).

The E2E showcase mocks the API; this keeps its backdrop responses identical to what the service returns.
Run: uv run python scripts/export_backdrop_fixtures.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.schemas.heritage import HeritageBackdropResponse  # noqa: E402
from app.services.heritage_service import SiteView, pick_backdrops  # noqa: E402

SEEDS = ROOT / "data" / "seeds"
OUT = ROOT.parent / "frontend" / "e2e" / "fixtures" / "backdrops.json"
ROUTES = {
    "city:bengaluru": "city:dehradun",
    "city:agra": "city:dehradun",
    "city:jaipur": "city:delhi",
    "city:goa": "city:mumbai",
}


def main() -> None:
    doc = json.loads((SEEDS / "heritage_sites.json").read_text(encoding="utf-8"))
    sites = [
        SiteView(
            id=s["id"],
            name=s["name"],
            category=s["category"],
            district=s["district"],
            state=s["state"],
            lat=s["lat"],
            lon=s["lon"],
            is_unesco=s["is_unesco"],
            prominence_rank=s["prominence_rank"],
            images=s["images"],
            location=s["location"],
        )
        for s in doc["sites"]
    ]
    with open(SEEDS / "cities.csv", encoding="utf-8") as f:
        cities = {c["id"]: c for c in csv.DictReader(f)}

    def pt(cid: str) -> tuple[float, float]:
        return float(cities[cid]["lat"]), float(cities[cid]["lon"])

    out = {}
    for dest, origin in ROUTES.items():
        items = pick_backdrops(
            sites,
            pt(dest),
            cities[dest]["state"],
            origin=pt(origin),
            variant="e2e",
            dest_name=cities[dest]["name"],
        )
        resp = HeritageBackdropResponse(
            destination_id=dest, destination_name=cities[dest]["name"], items=items
        )
        out[dest] = resp.model_dump(mode="json")
        print(dest, "->", [(b.site_name, b.tier, b.place) for b in items])
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
