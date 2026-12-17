"""Handoff ticket card (D-029): what the traveller needs to find and book exactly this leg on the provider's
own site. Pure: built only from the stored offer snapshot; never claims availability or a booking.

Deep links: IRCTC has no public deep-link format, so trains get the official search page plus a card with the
train number, stations, date and class to enter. Bus route pages follow URL patterns seen in public search
results on 2026-12-16 (not fetched); a city slug can differ on a site, so the aggregator home pages stay as
fallbacks."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote

from app.clock import IST
from app.domain.money import whole_rupees
from app.providers.buses.handoff import bus_route_links

IRCTC_SEARCH = "https://www.irctc.co.in/nget/train-search"
NTES = "https://enquiry.indianrail.gov.in/mntes/"


def _code(loc: str | None) -> str | None:
    if not loc or ":" not in loc:
        return None
    kind, val = loc.split(":", 1)
    return val.upper() if kind in ("stn", "apt") else None


def _dt(v: Any) -> datetime | None:
    if isinstance(v, datetime):
        return v
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v)
        except ValueError:
            return None
    return None


def _when(v: Any) -> str | None:
    d = _dt(v)
    return d.astimezone(IST).strftime("%a %d %b %Y, %H:%M IST") if d else None


def _date(v: Any) -> str | None:
    d = _dt(v)
    return d.astimezone(IST).strftime("%d %b %Y") if d else None


def _attr(attrs: dict, key: str) -> Any:
    v = (attrs or {}).get(key)
    if isinstance(v, dict) and "value" in v:
        return v.get("value")
    return v


def _rupees(minor: int | None) -> str:
    return f"₹{whole_rupees(minor):,}"


def _fare(snap: dict) -> str | None:
    p = snap.get("price") or {}
    lo, hi = p.get("min_minor"), p.get("max_minor")
    if lo is None:
        return None
    label = ((snap.get("provenance") or {}).get("price") or {}).get("label") or "UNAVAILABLE"
    rng = _rupees(lo) if hi in (None, lo) else f"{_rupees(lo)}–{_rupees(hi)}"
    word = {"LIVE": "live fare", "CACHED": "cached fare", "ESTIMATED": "estimate", "SIMULATED": "simulated"}
    return f"{rng} ({word.get(label, label.lower())})"


def card(snap: dict) -> dict[str, Any]:
    """{links, details, note} for one leg snapshot. Details are label/value pairs, all from the snapshot."""
    mode = snap.get("mode")
    attrs = snap.get("attributes") or {}
    det: list[dict[str, str]] = []

    def add(label: str, value: Any) -> None:
        if value not in (None, "", []):
            det.append({"label": label, "value": str(value)})

    if snap.get("is_simulated"):
        return {
            "links": [],
            "details": [],
            "note": "Simulated listing: book it in the demo; no provider site.",
        }

    if mode == "TRAIN":
        num = attrs.get("train_number") or snap.get("service_id")
        name = (snap.get("service_name") or "").removeprefix(f"{num} ").strip() if num else None
        add("Train number", num)
        add("Train name", name)
        add("From station", _code(snap.get("from_loc")) or snap.get("from_city"))
        add("To station", _code(snap.get("to_loc")) or snap.get("to_city"))
        add("Journey date", _date(snap.get("depart_at")))
        add("Departs", _when(snap.get("depart_at")))
        add("Arrives", _when(snap.get("arrive_at")))
        classes = attrs.get("classes_available") or [c.get("code") for c in snap.get("classes") or []]
        add("Classes on this train", ", ".join(c for c in classes if c))
        add("Fare", _fare(snap))
        links = [{"title": "Search this train on IRCTC", "url": IRCTC_SEARCH}]
        if num:
            links.append({"title": f"Running status of {num} on NTES", "url": NTES})
        return {
            "links": links,
            "details": det,
            "note": "IRCTC has no direct link to one train: enter these details on IRCTC. Seat availability "
            "is shown only there; the timetable here is a static snapshot.",
        }

    if mode == "BUS":
        add("From", snap.get("from_city"))
        add("To", snap.get("to_city"))
        add("Journey date", _date(snap.get("depart_at")))
        add("Departs", _when(snap.get("depart_at")))
        add("Arrives", _when(snap.get("arrive_at")))
        add("Operator", _attr(attrs, "operator_name"))
        ac = _attr(attrs, "ac")
        add("Bus type", None if ac is None else ("AC" if ac else "Non-AC"))
        seats = _attr(attrs, "seat_types")
        add("Seats", ", ".join(seats) if seats else None)
        bp, dp = _attr(attrs, "boarding_points"), _attr(attrs, "dropping_points")
        add("Boarding points", ", ".join(map(str, bp)) if bp else None)
        add("Dropping points", ", ".join(map(str, dp)) if dp else None)
        add("Fare", _fare(snap))
        return {
            "links": bus_route_links(snap.get("from_city"), snap.get("to_city")),
            "details": det,
            "note": "Route pages list the operators running that day; pick the date there. If a route page "
            "is not found, use a home page.",
        }

    if mode == "FLIGHT":
        add("Airline", attrs.get("airline"))
        add("Flight", ", ".join(attrs.get("flight_numbers") or []))
        add("From airport", _code(snap.get("from_loc")) or snap.get("from_city"))
        add("To airport", _code(snap.get("to_loc")) or snap.get("to_city"))
        add("Departs", _when(snap.get("depart_at")))
        add("Arrives", _when(snap.get("arrive_at")))
        add("Stops", attrs.get("stops"))
        add("Fare", _fare(snap))
        url = snap.get("handoff_url")
        if not url:
            frm, to = _code(snap.get("from_loc")) or "", _code(snap.get("to_loc")) or ""
            q = quote(
                f"Flights from {frm} to {to} on {(_dt(snap.get('depart_at')) or datetime.now(IST)).astimezone(IST).date()}"
            )
            url = f"https://www.google.com/travel/flights?q={q}"
        return {"links": [{"title": "Open this fare", "url": url}], "details": det, "note": None}

    if mode == "HOTEL":
        prop = snap.get("property") or {}
        add("Property", prop.get("name"))
        add("Address", prop.get("address"))
        add("Check-in", _date(snap.get("depart_at")))
        add("Check-out", _date(snap.get("arrive_at")))
        url = snap.get("handoff_url") or prop.get("handoff_url")
        return {
            "links": [{"title": "Property site or map", "url": url}] if url else [],
            "details": det,
            "note": "Room prices and availability are only on the property's own site.",
        }

    return {"links": [], "details": det, "note": None}
