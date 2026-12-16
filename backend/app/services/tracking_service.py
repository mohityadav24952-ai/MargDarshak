"""Live flight position for one journey leg (D-027). Plain code, no LLM, changes no booking state.

Only flights have a position source (OpenSky). Trains and buses are tracked in the browser from the traveller's
own phone (frontend `lib/tracking.ts`); their coordinates never reach this service.

The provider is called only inside the leg's flight window (45 min before departure to 45 min after the scheduled
arrival), at most once per route box every CACHE_S seconds for the whole process, and within the daily quota.
Outside those limits the answer says so instead of calling. Nothing is cached in the database: a position older
than its last contact limit is never shown as LIVE.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.config import get_settings
from app.db_models import Journey
from app.errors import NotFound
from app.providers import quota
from app.providers.flights.opensky import (
    ATTRIBUTION,
    AircraftState,
    Box,
    OpenSkyClient,
    OpenSkyError,
    callsign_for,
    match,
    route_box,
)
from app.repositories import journeys as jrepo
from app.repositories import locations as locrepo

WINDOW_BEFORE = timedelta(minutes=45)
WINDOW_AFTER = timedelta(minutes=45)
CACHE_S = 30
NEXT_CHECK_S = 60

_cache: dict[Box, tuple[float, datetime, list[AircraftState]]] = {}
_client: OpenSkyClient | None = None


def _opensky() -> OpenSkyClient:
    global _client
    if _client is None:
        _client = OpenSkyClient()
    return _client


def reset_cache() -> None:
    _cache.clear()


def _unavailable(base: dict[str, Any], status: str, note: str) -> dict[str, Any]:
    return {
        **base,
        "status": status,
        "position": None,
        "last_contact": None,
        "provenance": {"label": "UNAVAILABLE", "source": "opensky", "note": note},
        "note": note,
    }


def in_window(depart_at: datetime | None, arrive_at: datetime | None, now: datetime) -> bool:
    if depart_at is None or arrive_at is None:
        return False
    return depart_at - WINDOW_BEFORE <= now <= arrive_at + WINDOW_AFTER


async def flight_position(
    db: AsyncSession,
    j: Journey,
    leg_id: uuid.UUID,
    *,
    client: OpenSkyClient | None = None,
    quota_store=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or clock.now()
    leg = await jrepo.leg(db, leg_id, j.id)
    if leg is None:
        raise NotFound("Leg not found.")
    snap = leg.offer_snapshot or {}
    numbers = list(((snap.get("attributes") or {}).get("flight_numbers")) or [])
    base: dict[str, Any] = {
        "leg_id": leg.id,
        "flight_number": numbers[0] if len(numbers) == 1 else None,
        "callsign": None,
        "checked_at": now,
        "next_check_s": NEXT_CHECK_S,
        "attribution": ATTRIBUTION,
    }
    if leg.mode != "FLIGHT":
        return _unavailable(base, "unsupported", "Only flights have a live position source.")
    if snap.get("is_simulated"):
        return _unavailable(base, "unsupported", "Simulated listings have no aircraft to track.")
    if not get_settings().opensky_enabled:
        return _unavailable(base, "unavailable", "Flight positions are turned off on this server.")
    if len(numbers) != 1:
        return _unavailable(
            base, "unsupported", "Connecting flights cannot be matched to one aircraft reliably."
        )
    callsign = callsign_for(numbers[0])
    if callsign is None:
        return _unavailable(
            base,
            "not_matched",
            "This airline's radio callsign is not in the verified list, so the aircraft cannot be identified.",
        )
    base["callsign"] = callsign
    if not in_window(leg.depart_at, leg.arrive_at, now):
        return _unavailable(
            base,
            "outside_window",
            "Positions are checked from 45 minutes before departure to 45 minutes after arrival.",
        )
    places = await locrepo.get_many(db, [x for x in (leg.from_location_id, leg.to_location_id) if x])
    a, b = places.get(leg.from_location_id or ""), places.get(leg.to_location_id or "")
    if not a or not b or a.lat is None or a.lon is None or b.lat is None or b.lon is None:
        return _unavailable(base, "unavailable", "Airport coordinates are missing for this leg.")
    box = route_box((a.lat, a.lon), (b.lat, b.lon))

    hit = _cache.get(box)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        fetched_at, states = hit[1], hit[2]
    else:
        store = quota_store or quota.DbQuota()
        if not await quota.consume(store, "opensky"):
            return _unavailable(
                base, "unavailable", "Today's flight-position allowance is used up. Try tomorrow."
            )
        try:
            states = await (client or _opensky()).states(box)
        except OpenSkyError as e:
            note = f"{e}. Try again in a minute."
            if e.retry_after_s:
                note = f"{e}. Try again in {max(1, e.retry_after_s // 60)} min."
            return _unavailable(base, "unavailable", note)
        fetched_at = now
        _cache[box] = (time.monotonic(), fetched_at, states)

    state, reason = match(states, callsign, now)
    if state is None:
        return _unavailable(base, "not_matched", f"Not shown: {reason}.")
    return {
        **base,
        "status": "live",
        "position": {
            "lat": state.lat,
            "lon": state.lon,
            "altitude_m": state.geo_altitude_m if state.geo_altitude_m is not None else state.baro_altitude_m,
            "ground_speed_kmh": round(state.velocity_ms * 3.6) if state.velocity_ms is not None else None,
            "track_deg": state.true_track_deg,
            "on_ground": state.on_ground,
        },
        "last_contact": state.last_contact,
        "provenance": {
            "label": "LIVE",
            "source": "opensky",
            "fetched_at": fetched_at,
            "note": f"ADS-B position of callsign {callsign}, {reason}",
        },
        "note": "Aircraft position from The OpenSky Network.",
    }
