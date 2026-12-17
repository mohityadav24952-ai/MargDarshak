"""Hotel discovery (§5, P3): real OSM properties (STATIC facts) + simulated room offers only in Demo Mode;
Live Mode shows the property with a handoff link and UNAVAILABLE price/availability."""

from __future__ import annotations

from datetime import date

import structlog

from app.errors import NotFound, ValidationFailed
from app.providers.hotels.osm import Property, handoff_url, property_provenance
from app.providers.registry import get_registry

log = structlog.get_logger()

MAX_NIGHTS = 30


def property_out(
    p: Property, city_name: str, is_demo: bool, check_in: date, check_out: date, registry
) -> dict:
    out = {
        "id": p.id,
        "city_id": p.city_id,
        "kind": p.kind,
        "name": p.name,
        "address": p.address,
        "lat": p.lat,
        "lon": p.lon,
        "stars": p.stars,
        "website": p.website,
        "handoff_url": handoff_url(p, city_name),
        "provenance": property_provenance(),
        "room_offers": [],
    }
    if is_demo:
        out["room_offers"] = registry.sim("sim_rooms", True).offers(p, check_in, check_out, True)
    return out


def _check_dates(check_in: date, check_out: date) -> None:
    n = (check_out - check_in).days
    if n <= 0 or n > MAX_NIGHTS:
        raise ValidationFailed("Check-out must be 1–30 nights after check-in.")


async def search(
    city_id: str,
    city_name: str,
    check_in: date,
    check_out: date,
    kind: str | None,
    is_demo: bool,
    limit: int = 20,
    registry=None,
) -> dict:
    _check_dates(check_in, check_out)
    registry = registry or get_registry()
    adapter = registry.real["osm_hotels"]
    props = await adapter.properties(city_id, [kind] if kind else None, limit)
    return {
        "city_id": city_id,
        "check_in": check_in,
        "check_out": check_out,
        "is_demo": is_demo,
        "attribution": adapter.attribution,
        "properties": [property_out(p, city_name, is_demo, check_in, check_out, registry) for p in props],
        "note": None if is_demo else "Prices and availability are on each property's site; book there.",
    }


async def stay_snapshot(
    hotel_id: str,
    room_offer_ref: str | None,
    check_in: date,
    check_out: date,
    is_demo: bool,
    city_name: str = "",
    registry=None,
) -> dict:
    """LegOption-shaped snapshot for a stay leg. Demo + room offer → SIMULATED; otherwise HANDOFF with no price."""
    from app.providers.simulated.hotel_rooms import room_offers, stay_offer_snapshot

    _check_dates(check_in, check_out)
    registry = registry or get_registry()
    p = await registry.real["osm_hotels"].store.get(hotel_id)
    if p is None:
        raise NotFound("Hotel not found.")
    if room_offer_ref:
        if not is_demo:
            raise ValidationFailed("Room offers exist only in Demo Mode.")
        room = next(
            (r for r in room_offers(p, check_in, check_out) if r["offer_ref"] == room_offer_ref), None
        )
        if room is None:
            raise ValidationFailed("That room offer is no longer available; pick another.")
        return stay_offer_snapshot(p, room, check_in, check_out)
    from datetime import datetime, time

    from app.route_engine.timetable import IST

    ci = datetime.combine(check_in, time(14, 0), tzinfo=IST)
    co = datetime.combine(check_out, time(11, 0), tzinfo=IST)
    prov = property_provenance()
    return {
        "option_ref": f"osm:{p.id}:{check_in}:{check_out}",
        "mode": "HOTEL",
        "offer_provider_id": "osm_hotels",
        "service_name": p.name,
        "from_loc": p.city_id,
        "to_loc": p.city_id,
        "from_city": p.city_id,
        "to_city": p.city_id,
        "depart_at": ci.isoformat(),
        "arrive_at": co.isoformat(),
        "duration_min": int((co - ci).total_seconds() // 60),
        "price": None,
        "attributes": {},
        "provenance": prov,
        "property": {
            "id": p.id,
            "name": p.name,
            "kind": p.kind,
            "address": p.address,
            "lat": p.lat,
            "lon": p.lon,
        },
        "booking_mode": "HANDOFF",
        "handoff_url": handoff_url(p, city_name),
        "is_simulated": False,
    }


def city_stay_snapshot(
    city_id: str, city_name: str, check_in: date, check_out: date, guests: int, rooms: int
) -> dict:
    """A stay in a city with no property chosen yet (D-035): dates and party only, booked on a provider's site."""
    from datetime import datetime, time

    from app.providers.hotels.stay_handoff import stay_provenance, stay_search_url
    from app.route_engine.timetable import IST

    _check_dates(check_in, check_out)
    ci = datetime.combine(check_in, time(14, 0), tzinfo=IST)
    co = datetime.combine(check_out, time(11, 0), tzinfo=IST)
    return {
        "option_ref": f"stay:{city_id}:{check_in}:{check_out}",
        "mode": "HOTEL",
        "offer_provider_id": "stay_handoff",
        "service_name": f"Stay in {city_name}",
        "from_loc": city_id,
        "to_loc": city_id,
        "from_city": city_id,
        "to_city": city_id,
        "depart_at": ci.isoformat(),
        "arrive_at": co.isoformat(),
        "duration_min": int((co - ci).total_seconds() // 60),
        "price": None,
        "attributes": {"guests": guests, "rooms": rooms},
        "provenance": stay_provenance(),
        "property": None,
        "booking_mode": "HANDOFF",
        "handoff_url": stay_search_url(city_name, check_in, check_out, guests, rooms),
        "is_simulated": False,
    }


async def offers(
    city_id: str, city_name: str, check_in: date, check_out: date, adults: int, registry=None
) -> dict:
    """Live hotel prices (D-036): Google Hotels via SerpApi, cached for 6 h (CACHED after the first fetch), quota
    shared with flights. Never raises for provider trouble: says UNAVAILABLE and why, with the Google search link."""
    from app import clock
    from app.domain.provenance import cache_age_state
    from app.providers import quota as quota_mod
    from app.providers.base import ProviderError
    from app.providers.cache import FLIGHT_TTL, cache_key
    from app.providers.hotels.serpapi_hotels import fetched_label, google_hotels_url, normalize

    _check_dates(check_in, check_out)
    registry = registry or get_registry()
    adapter = registry.real["serpapi_hotels"]
    url = google_hotels_url(city_name, check_in, check_out)
    out = {
        "city_id": city_id,
        "check_in": check_in,
        "check_out": check_out,
        "adults": adults,
        "source": adapter.display_name,
        "search_url": url,
        "offers": [],
        "label": "UNAVAILABLE",
        "fetched_at": None,
        "reason": None,
    }
    key = cache_key(
        "serpapi_hotels", city=city_id, ci=check_in.isoformat(), co=check_out.isoformat(), adults=adults
    )
    hit = await registry.cache.get(key)
    if hit and cache_age_state(hit[1], clock.now()) != "expired":
        return {
            **out,
            "offers": normalize(hit[0], url),
            "label": fetched_label(hit[1], clock.now()),
            "fetched_at": hit[1],
        }
    if not adapter.configured():
        return {**out, "reason": "Live hotel prices are not set up on this server."}
    if not await quota_mod.consume(registry.quota, "serpapi_hotels"):
        return {
            **out,
            "reason": "The free live-price allowance is used up for now. Try again later or search on Google.",
        }
    try:
        raw = await adapter.fetch(city_name, check_in, check_out, adults)
    except ProviderError as e:
        log.warning("serpapi_hotels_failed", error=type(e).__name__)
        return {**out, "reason": "Live hotel prices could not be loaded right now."}
    now = clock.now()
    await registry.cache.put(
        key,
        adapter.id,
        {"city": city_id, "ci": str(check_in), "co": str(check_out), "adults": adults},
        raw,
        now,
        now + FLIGHT_TTL,
    )
    rows = normalize(raw, url)
    return {
        **out,
        "offers": rows,
        "label": "LIVE",
        "fetched_at": now,
        "reason": None if rows else "Google Hotels returned no properties for these dates.",
    }
