"""Load data/seeds/heritage_sites.json into heritage_sites (D-015). Idempotent upsert by id.

Touches only heritage_sites; never other tables or user data. city_id is kept only when that
city exists in locations (run scripts/load_locations.py first for city links).
Usage: uv run python scripts/load_heritage.py [--dry-run]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402

SEED = ROOT / "data" / "seeds" / "heritage_sites.json"
COLUMNS = (
    "id name asi_name location district state asi_circle lat lon city_id city_distance_km category "
    "wikidata_id asi_monument_id commons_category is_unesco sitelinks prominence_rank images"
).split()


def search_text(s: dict) -> str:
    parts = [s["name"], s["asi_name"], s.get("location"), s.get("district"), s.get("state"), s["category"]]
    return " ".join(p.lower() for p in parts if p)


def build_rows(doc: dict, known_cities: set[str] | None = None) -> list[dict]:
    rows = []
    for s in doc["sites"]:
        row = {c: s.get(c) for c in COLUMNS}
        if known_cities is not None and row["city_id"] not in known_cities:
            row["city_id"] = None
            row["city_distance_km"] = None
        row["provenance"] = "STATIC"
        row["source"] = "asi-bhuvan+wikidata+commons"
        row["search_text"] = search_text(s)
        rows.append(row)
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("seed has duplicate ids; rebuild it")
    return rows


async def write(doc: dict) -> None:
    from sqlalchemy import func, select, text
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import HeritageSite

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    async with session_scope() as db:
        cities = set((await db.execute(text("SELECT id FROM locations WHERE kind = 'city'"))).scalars())
        rows = build_rows(doc, cities)
        for i in range(0, len(rows), 500):
            chunk = rows[i : i + 500]
            stmt = insert(HeritageSite).values(chunk)
            cols = {c: getattr(stmt.excluded, c) for c in chunk[0] if c != "id"}
            cols["updated_at"] = func.now()
            await db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=cols))
    async with session_scope() as db:
        n = (await db.execute(select(func.count()).select_from(HeritageSite))).scalar_one()
        ids = {r["id"] for r in rows}
        present = (
            await db.execute(select(func.count()).where(HeritageSite.id.in_(ids)).select_from(HeritageSite))
        ).scalar_one()
        with_img = (
            await db.execute(text("SELECT count(*) FROM heritage_sites WHERE jsonb_array_length(images) > 0"))
        ).scalar_one()
    print(f"heritage_sites rows: {n} (seed rows present: {present}/{len(ids)}, with images: {with_img})")
    print(f"city links kept: {sum(1 for r in rows if r['city_id'])} (cities in locations: {len(cities)})")
    if present != len(ids):
        raise SystemExit("verification failed: not every seed row is in the table")


if __name__ == "__main__":
    doc = json.loads(SEED.read_text(encoding="utf-8"))
    rows = build_rows(doc)
    print(f"seed: {len(rows)} sites, {sum(len(r['images']) for r in rows)} images; stats {doc['stats']}")
    if "--dry-run" not in sys.argv:
        run_async(write(doc))
