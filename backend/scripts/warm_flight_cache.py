"""Warm demo corridors: 5 corridors × 3 dates (+7, +14, +21 days) via SerpApi, within caps (§5.4).

Skips a pair whose cache entry is younger than 24 h; stops when the SerpApi quota is reached. Writes only
provider_cache (prices are real SerpApi responses, shown as CACHED with their fetch date).
Usage: uv run python scripts/warm_flight_cache.py [--dry-run]
"""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402

OFFSETS = (7, 14, 21)


def plan(today) -> list[tuple[str, str, object]]:
    raw = yaml.safe_load((ROOT / "data" / "seeds" / "demo_corridors.yaml").read_text(encoding="utf-8"))
    out = []
    for c in raw["corridors"]:
        for a, b in c.get("flight_segments") or []:
            for off in OFFSETS:
                out.append((a, b, today + timedelta(days=off)))
    return out


async def main(dry_run: bool = False) -> None:
    from app import clock
    from app.config import get_settings
    from app.db import init_engine, session_scope
    from app.domain.enums import Mode
    from app.domain.provenance import CACHE_AMBER_AFTER
    from app.providers import http, quota
    from app.providers.cache import DbCache
    from app.providers.flights.ignav import IgnavAdapter
    from app.providers.flights.search import FlightSearch
    from app.providers.flights.serpapi import SerpApiFlightsAdapter
    from app.providers.quota import DbQuota
    from app.repositories import search as repo
    from app.route_engine.engine import RefData

    jobs = plan(clock.today_ist())
    if dry_run:
        for j in jobs:
            print("would warm", *j)
        return
    if not get_settings().serpapi_api_key:
        sys.exit("SERPAPI_API_KEY is not set (see USER_ACTION_CHECKLIST.md)")
    init_engine()
    async with session_scope() as db:
        ref = RefData.from_rows(*await repo.reference_rows(db))
    serp = SerpApiFlightsAdapter()
    fs = FlightSearch(IgnavAdapter(), serp, DbCache(), DbQuota())
    warmed = skipped = 0
    try:
        for a, b, d in jobs:
            q = ref.leg_query(Mode.FLIGHT, a, b, d, False, 1)
            for o in q.origin_codes:
                for dst in q.destination_codes:
                    hit = await fs.cache.get(fs._key(serp.id, q, o, dst))
                    if hit and clock.now() - hit[1] < CACHE_AMBER_AFTER:
                        skipped += 1
                        continue
                    if not await quota.consume(fs.quota, serp.id):
                        print(f"SerpApi quota reached after {warmed} calls; stopping")
                        return
                    try:
                        opts = await fs._live(serp, q, o, dst)
                        warmed += 1
                        print(f"warmed {o}->{dst} {d}: {len(opts)} options")
                    except Exception as e:  # noqa: BLE001
                        print(f"failed {o}->{dst} {d}: {type(e).__name__}")
    finally:
        await http.close()
        print(f"done: {warmed} warmed, {skipped} still fresh")


if __name__ == "__main__":
    run_async(main("--dry-run" in sys.argv))
