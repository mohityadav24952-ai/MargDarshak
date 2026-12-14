"""Build transfer_times between members of each city (station ↔ airport ↔ bus point ↔ city centre).

All values are ESTIMATED (haversine × 1.4 / 22 km/h + 20 min) unless a STATIC override exists in
data/seeds/transfer_overrides.csv (none yet; never invented).
Usage: uv run python scripts/build_transfer_times.py
"""

from __future__ import annotations

import sys
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402
from app.route_engine.geo import haversine_km, intra_city_transfer_min  # noqa: E402


def build(locs: list[dict]) -> list[dict]:
    by_city: dict[str, list[dict]] = {}
    for loc in locs:
        if loc["kind"] == "city":
            by_city.setdefault(loc["id"], []).append(loc)
        elif loc["city_id"] and (loc["kind"] != "rail_station" or loc["has_major_station"]):
            by_city.setdefault(loc["city_id"], []).append(loc)
    rows = []
    for members in by_city.values():
        for a, b in permutations(members, 2):
            if a["lat"] is None or b["lat"] is None:
                continue
            km = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
            rows.append(
                {
                    "from_location_id": a["id"],
                    "to_location_id": b["id"],
                    "minutes": max(intra_city_transfer_min(km), 1),
                    "distance_km": round(km, 1),
                    "provenance": "ESTIMATED",
                }
            )
    return rows


async def main() -> None:
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import Location, TransferTime

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    async with session_scope() as db:
        locs = [
            dict(
                id=r.id,
                kind=r.kind,
                city_id=r.city_id,
                lat=r.lat,
                lon=r.lon,
                has_major_station=r.has_major_station,
            )
            for r in (await db.execute(select(Location))).scalars()
        ]
        rows = build(locs)
        for i in range(0, len(rows), 2000):
            stmt = insert(TransferTime).values(rows[i : i + 2000])
            await db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["from_location_id", "to_location_id"],
                    set_={"minutes": stmt.excluded.minutes, "distance_km": stmt.excluded.distance_km},
                    where=TransferTime.provenance == "ESTIMATED",
                )
            )
    print(f"transfer_times upserted: {len(rows)}")


if __name__ == "__main__":
    run_async(main())
