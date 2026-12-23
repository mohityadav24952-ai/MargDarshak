"""Load locations: seeded cities + Datameet stations (CC0) + OurAirports airports (public domain) + bus points.

Usage: uv run python scripts/load_locations.py [--dry-run]
Never invents coordinates for stations/airports: they come from the datasets; missing codes are reported.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402

RAW = ROOT / "data" / "raw"
SEEDS = ROOT / "data" / "seeds"
STATION_CITY_RADIUS_KM = 25
AIRPORT_CITY_RADIUS_KM = 45


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def slug(s: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in s.lower()).strip("-").replace("--", "-")


def search_text(name: str, alts: list[str], code: str | None, state: str | None = None) -> str:
    return " ".join([name.lower(), *[a.lower() for a in alts], (code or "").lower()]).strip()


def read_cities() -> list[dict]:
    with open(SEEDS / "cities.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_rows(raw: Path = RAW) -> tuple[list[dict], dict]:
    cities = read_cities()
    rows: list[dict] = []
    report = {"missing_stations": [], "missing_airports": []}
    city_pts = {c["id"]: (float(c["lat"]), float(c["lon"])) for c in cities}
    seeded_station: dict[str, str] = {}
    seeded_airport: dict[str, str] = {}
    for c in cities:
        for code in filter(None, c["stations"].split("|")):
            seeded_station[code] = c["id"]
        for code in filter(None, c["airports"].split("|")):
            seeded_airport[code] = c["id"]

    stations = json.loads((raw / "stations.json").read_text(encoding="utf-8"))["features"]
    st_by_code = {}
    for f in stations:
        p = f["properties"]
        if f.get("geometry") and p.get("code"):
            st_by_code[p["code"]] = (p, f["geometry"]["coordinates"])

    airports = []
    with open(raw / "airports.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (
                r["iso_country"] == "IN"
                and r["iata_code"]
                and r["type"] in ("large_airport", "medium_airport", "small_airport")
                and r["scheduled_service"] == "yes"
            ):
                airports.append(r)
    ap_by_iata = {a["iata_code"]: a for a in airports}

    has_airport = {cid for code, cid in seeded_airport.items() if code in ap_by_iata}
    has_station = {cid for code, cid in seeded_station.items() if code in st_by_code}

    for c in cities:
        alts = [a for a in c["alt_names"].split("|") if a]
        rows.append(
            dict(
                id=c["id"],
                kind="city",
                name=c["name"],
                alt_names=alts,
                code=None,
                city_id=None,
                state=c["state"],
                lat=float(c["lat"]),
                lon=float(c["lon"]),
                popularity=int(c["popularity"] or 0),
                hub_rank=int(c["hub_rank"]) if c["hub_rank"] else None,
                has_airport=c["id"] in has_airport,
                has_major_station=c["id"] in has_station,
                source="seed",
                search_text=search_text(c["name"], alts, None),
            )
        )
        if c["bus_point"]:
            bp = f"busp:{c['id'].split(':', 1)[1]}-{slug(c['bus_point'])}"[:80]
            rows.append(
                dict(
                    id=bp,
                    kind="bus_point",
                    name=c["bus_point"],
                    alt_names=[c["name"]],
                    code=None,
                    city_id=c["id"],
                    state=c["state"],
                    lat=float(c["lat"]),
                    lon=float(c["lon"]),
                    popularity=5,
                    hub_rank=None,
                    has_airport=False,
                    has_major_station=False,
                    source="seed",
                    search_text=search_text(c["bus_point"], [c["name"]], None),
                )
            )

    for code in seeded_station:
        if code not in st_by_code:
            report["missing_stations"].append(code)
    for code in seeded_airport:
        if code not in ap_by_iata:
            report["missing_airports"].append(code)

    for code, (p, (lon, lat)) in st_by_code.items():
        city = seeded_station.get(code)
        if city is None:
            near = min(city_pts.items(), key=lambda kv: haversine((lat, lon), kv[1]))
            if haversine((lat, lon), near[1]) <= STATION_CITY_RADIUS_KM:
                city = near[0]
        name = p["name"].title()
        rows.append(
            dict(
                id=f"stn:{code}",
                kind="rail_station",
                name=name,
                alt_names=[],
                code=code,
                city_id=city,
                state=p.get("state"),
                lat=lat,
                lon=lon,
                popularity=20 if code in seeded_station else 0,
                hub_rank=None,
                has_airport=False,
                has_major_station=code in seeded_station,
                source="datameet",
                search_text=search_text(name, [], code),
            )
        )

    for iata, a in ap_by_iata.items():
        lat, lon = float(a["latitude_deg"]), float(a["longitude_deg"])
        city = seeded_airport.get(iata)
        if city is None:
            near = min(city_pts.items(), key=lambda kv: haversine((lat, lon), kv[1]))
            if haversine((lat, lon), near[1]) <= AIRPORT_CITY_RADIUS_KM:
                city = near[0]
        alts = [a["municipality"]] if a["municipality"] else []
        rows.append(
            dict(
                id=f"apt:{iata}",
                kind="airport",
                name=a["name"],
                alt_names=alts,
                code=iata,
                city_id=city,
                state=None,
                lat=lat,
                lon=lon,
                popularity=25 if iata in seeded_airport else 5,
                hub_rank=None,
                has_airport=True,
                has_major_station=False,
                source="ourairports",
                search_text=search_text(a["name"], alts, iata),
            )
        )
    # state for airports from their city
    cstate = {c["id"]: c["state"] for c in cities}
    for r in rows:
        if r["kind"] == "airport" and r["city_id"]:
            r["state"] = cstate[r["city_id"]]
    return rows, report


async def write(rows: list[dict]) -> None:
    from sqlalchemy import text
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import Location

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    cities = [r for r in rows if r["kind"] == "city"]
    others = [r for r in rows if r["kind"] != "city"]
    async with session_scope() as db:
        for batch in (cities, others):
            for i in range(0, len(batch), 1000):
                chunk = batch[i : i + 1000]
                stmt = insert(Location).values(chunk)
                cols = {c: getattr(stmt.excluded, c) for c in chunk[0] if c != "id"}
                await db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=cols))
        n = (await db.execute(text("SELECT count(*) FROM locations"))).scalar_one()
    print(f"locations rows: {n}")


if __name__ == "__main__":
    rows, report = build_rows()
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print("built:", kinds)
    print("missing seeded station codes (not in Datameet):", report["missing_stations"])
    print("missing seeded airport codes (not in OurAirports scheduled):", report["missing_airports"])
    if "--dry-run" not in sys.argv:
        run_async(write(rows))
