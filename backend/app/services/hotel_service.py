"""Hotel discovery (§5, P3): real OSM properties (STATIC facts) + simulated room offers only in Demo Mode;
Live Mode shows the property with a handoff link and UNAVAILABLE price/availability."""

from __future__ import annotations

from datetime import date

from app.errors import NotFound, ValidationFailed
from app.providers.hotels.osm import Property, handoff_url, property_provenance
from app.providers.registry import get_registry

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
