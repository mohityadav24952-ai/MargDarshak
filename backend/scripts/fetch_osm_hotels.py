"""Offline, sequential Overpass pull of hotels for demo cities only (ODbL, © OpenStreetMap contributors).

Respects the Overpass usage policy: one city at a time, 10 s pause, identifying User-Agent, timeout 60 s.
Usage: uv run python scripts/fetch_osm_hotels.py [city:goa ...]
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402

OVERPASS = "https://overpass-api.de/api/interpreter"
DEMO_CITIES = [
    "city:bengaluru",
    "city:delhi",
    "city:mumbai",
    "city:goa",
    "city:jaipur",
    "city:pune",
    "city:dehradun",
]
RADIUS_M = 12000
KIND = {"hotel": "hotel", "hostel": "hostel", "guest_house": "guest_house", "motel": "motel"}
UA = "MargDarshak/0.1 (portfolio travel planner; offline one-off hotel import)"


def query(lat: float, lon: float) -> str:
    return (
        f'[out:json][timeout:60];(node["tourism"~"^(hotel|hostel|guest_house|motel)$"]'
        f'(around:{RADIUS_M},{lat},{lon});way["tourism"~"^(hotel|hostel|guest_house|motel)$"]'
        f"(around:{RADIUS_M},{lat},{lon}););out center tags 300;"
    )


def to_rows(city_id: str, data: dict) -> list[dict]:
    now = datetime.now(UTC)
    rows = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name")
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if not name or lat is None or tags.get("tourism") not in KIND:
            continue
        addr = ", ".join(v for k in ("addr:housenumber", "addr:street", "addr:city") if (v := tags.get(k)))
        stars = tags.get("stars")
        rows.append(
            {
                "id": f"osm:{el['type']}/{el['id']}",
                "city_id": city_id,
                "kind": KIND[tags["tourism"]],
                "name": name,
                "lat": lat,
                "lon": lon,
                "address": addr or None,
                "website": tags.get("website"),
                "stars": int(stars) if stars and stars.isdigit() else None,
                "tags": {
                    k: v
                    for k, v in tags.items()
                    if k in ("phone", "wheelchair", "internet_access", "check_in", "check_out", "rooms")
                },
                "osm_version": el.get("version"),
                "fetched_at": now,
            }
        )
    return rows


async def main(cities: list[str]) -> None:
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import Hotel, Location

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    async with httpx.AsyncClient(timeout=90, headers={"User-Agent": UA}) as client:
        for cid in cities:
            async with session_scope() as db:
                city = await db.get(Location, cid)
            if city is None:
                print(f"skip {cid}: not loaded")
                continue
            resp = await client.post(OVERPASS, data={"data": query(city.lat, city.lon)})
            resp.raise_for_status()
            rows = to_rows(cid, resp.json())
            if rows:
                async with session_scope() as db:
                    stmt = insert(Hotel).values(rows)
                    await db.execute(
                        stmt.on_conflict_do_update(
                            index_elements=["id"],
                            set_={c: getattr(stmt.excluded, c) for c in rows[0] if c != "id"},
                        )
                    )
            print(f"{cid}: {len(rows)} properties")
            await asyncio.sleep(10)


if __name__ == "__main__":
    run_async(main(sys.argv[1:] or DEMO_CITIES))
