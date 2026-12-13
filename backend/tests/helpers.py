"""Shared test helpers (seeding a small, real subset of reference data)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

KEEP_STATIONS = {
    "DDN",
    "HW",
    "RK",
    "SRE",
    "MTC",
    "GZB",
    "NDLS",
    "DLI",
    "NZM",
    "ANVT",
    "SBC",
    "YPR",
    "BNC",
    "CSTM",
    "BCT",
    "LTT",
    "PUNE",
    "JP",
    "MAO",
    "DGHR",
    "JSME",
    "AWB",
    "AUBR",
    "BSP",
}


def reference_rows() -> list[dict]:
    import load_locations

    rows, _ = load_locations.build_rows()
    return [
        r
        for r in rows
        if r["kind"] in ("city", "bus_point", "airport")
        or (r["kind"] == "rail_station" and (r["code"] in KEEP_STATIONS or r["code"].startswith("DE")))
    ]


async def seed_reference() -> None:
    from sqlalchemy.dialects.postgresql import insert

    from app.db import session_scope
    from app.db_models import Location

    rows = reference_rows()
    cities = [r for r in rows if r["kind"] == "city"]
    others = [r for r in rows if r["kind"] != "city"]
    async with session_scope() as db:
        for batch in (cities, others):
            await db.execute(insert(Location).values(batch).on_conflict_do_nothing())
    try:
        from app.providers.registry import sync_providers_mirror

        await sync_providers_mirror()
    except ImportError:
        pass
