"""Calendar events for confirmed tickets (D-027). Plain code; builds links and files, changes nothing.

A leg becomes a calendar event only when both the leg and its active booking are CONFIRMED, by a supplier, a
sandbox, the traveller's own report after a handoff (with the reference they entered), or, in a Demo journey only,
the simulator (then every title and description says "Demo, no ticket issued"). A handoff that was opened but
not reported back, a pending, failed or cancelled booking is never an event; the reason is returned instead.

Output, for the traveller to review and save themselves (no OAuth, no server-side calendar access):
- a Google Calendar "template" link per confirmed leg and one for the whole journey (a single event from the
  first departure to the last arrival, with every leg in its description);
- an .ics file (all confirmed legs, or one) with the chosen reminders. Each event's UID is the leg id, so
  importing the same file again updates the event instead of adding a duplicate.
Times are stored in UTC and shown in IST (Asia/Kolkata), so overnight legs end on the right day.
No traveller names, phones, emails or ID numbers appear in any event.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import Booking, Journey
from app.repositories import journeys as jrepo
from app.repositories import locations as locrepo
from app.services.search_service import city_names, humanize_place_ids, place_label

IST = ZoneInfo("Asia/Kolkata")
GOOGLE_TEMPLATE = "https://calendar.google.com/calendar/render"
REAL_SOURCES = {"SUPPLIER", "SANDBOX", "USER_REPORTED"}
SOURCE_TEXT = {
    "SUPPLIER": "confirmed by the supplier",
    "SANDBOX": "confirmed by the supplier's sandbox",
    "USER_REPORTED": "booked by you on the provider's site",
    "SIMULATED": "Demo booking, no ticket issued",
}
MODE_WORD = {"FLIGHT": "Flight", "TRAIN": "Train", "BUS": "Bus", "CAB": "Cab"}
ALLOWED_REMINDERS = (15, 30, 60, 120, 180, 360, 1440, 2880)
DEFAULT_REMINDERS = (180, 1440)


def _ist(d: datetime) -> str:
    return d.astimezone(IST).strftime("%a %d %b %Y, %H:%M IST")


def _utc(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def exclusion_reason(leg_status: str, booking: Booking | None, is_demo: bool, has_times: bool) -> str | None:
    """None when the leg is a genuinely confirmed ticket; otherwise why it is left out."""
    if leg_status == "AWAITING_EXTERNAL_CONFIRMATION" or leg_status == "HANDOFF_REQUIRED":
        return "Not confirmed yet: after booking on the provider's site, mark it booked with its reference."
    if leg_status in ("CANCELLED", "CANCELLING", "CANCELLATION_PENDING_APPROVAL", "CANCEL_FAILED"):
        return "Cancelled or being cancelled."
    if leg_status in ("FAILED", "DISRUPTED"):
        return "This leg needs attention; it is not a valid ticket right now."
    if leg_status != "CONFIRMED" or booking is None or booking.status != "CONFIRMED":
        return "Not booked yet."
    src = booking.confirmation_source
    if src == "SIMULATED" and not is_demo:
        return "Not a real ticket."  # cannot happen under demo isolation; kept as a guard
    if src not in REAL_SOURCES and src != "SIMULATED":
        return "The confirmation source is unknown."
    if not has_times:
        return "Departure or arrival time is not known."
    return None


async def events(db: AsyncSession, j: Journey) -> dict[str, Any]:
    """Confirmed transport legs as events, plus the legs left out and why. Covers this journey only."""
    legs = [x for x in await jrepo.legs(db, j.id, active_only=True) if x.kind == "transport"]
    places = await locrepo.get_many(
        db, sorted({x for leg in legs for x in (leg.from_location_id, leg.to_location_id) if x})
    )
    names = await city_names(db)

    def place(loc_id: str | None, city: str | None) -> str:
        p = places.get(loc_id or "")
        if p is None:
            return city or "?"
        return f"{p.name} ({p.code})" if p.code else p.name

    out, left_out = [], []
    for leg in legs:
        b = await db.get(Booking, leg.active_booking_id) if leg.active_booking_id else None
        reason = exclusion_reason(leg.status, b, j.is_demo, bool(leg.depart_at and leg.arrive_at))
        snap = leg.offer_snapshot or {}
        name = snap.get("service_name") or MODE_WORD.get(leg.mode, leg.mode.title())
        route = f"{place_label(names, snap.get('from_city'))} to {place_label(names, snap.get('to_city'))}"
        if reason or b is None or leg.depart_at is None or leg.arrive_at is None:
            left_out.append(
                {
                    "leg_id": leg.id,
                    "seq": leg.seq,
                    "title": f"{name}, {route}",
                    "reason": reason or "Not booked yet.",
                }
            )
            continue
        demo = b.confirmation_source == "SIMULATED"
        origin = place(leg.from_location_id, snap.get("from_city"))
        dest = place(leg.to_location_id, snap.get("to_city"))
        title = f"{'[Demo] ' if demo else ''}{MODE_WORD.get(leg.mode, leg.mode.title())} {name}: {route}"
        overnight = leg.arrive_at.astimezone(IST).date() != leg.depart_at.astimezone(IST).date()
        details = [
            f"Departs: {origin}, {_ist(leg.depart_at)}",
            f"Arrives: {dest}, {_ist(leg.arrive_at)}{' (next day)' if overnight else ''}",
            f"Service: {name}",
            f"Booking: {SOURCE_TEXT.get(b.confirmation_source or '', b.confirmation_source)}"
            + (f", reference {b.supplier_ref}" if b.supplier_ref else ""),
        ]
        sched = ((leg.provenance or {}).get("schedule") or {}).get("label")
        if sched:
            details.append(f"Times: {sched.lower()} data; check the ticket for the final times.")
        if leg.handoff_url:
            details.append(f"Ticket and booking: {leg.handoff_url}")
        if demo:
            details.append("Demo Mode: simulated booking. No ticket was issued.")
        details.append("Added from MargDarshak.")
        out.append(
            {
                "leg_id": leg.id,
                "seq": leg.seq,
                "mode": leg.mode,
                "title": title,
                "start": leg.depart_at,
                "end": leg.arrive_at,
                "location": origin,
                "details": "\n".join(details),
                "overnight": overnight,
                "is_demo_booking": demo,
                "booking_ref": b.supplier_ref,
                "version": leg.version,
            }
        )
    return {"events": out, "left_out": left_out}


def google_link(title: str, start: datetime, end: datetime, details: str, location: str) -> str:
    q = {
        "action": "TEMPLATE",
        "text": title,
        "dates": f"{_utc(start)}/{_utc(end)}",
        "ctz": "Asia/Kolkata",
        "details": details[:1800],
        "location": location,
    }
    return f"{GOOGLE_TEMPLATE}?{urlencode(q)}"


def whole_journey(
    j: Journey, evs: list[dict[str, Any]], names: dict[str, str] | None = None
) -> dict[str, Any] | None:
    if not evs:
        return None
    first, last = evs[0], evs[-1]
    demo = any(e["is_demo_booking"] for e in evs)
    title = f"{'[Demo] ' if demo else ''}{humanize_place_ids(j.title, names or {})}"
    lines = [f"{len(evs)} confirmed {'leg' if len(evs) == 1 else 'legs'}:"]
    for e in evs:
        lines.append(f"- {e['title']}: {_ist(e['start'])} to {_ist(e['end'])}")
    if demo:
        lines.append("Demo Mode: simulated bookings. No ticket was issued.")
    lines.append("Added from MargDarshak.")
    details = "\n".join(lines)
    return {
        "title": title,
        "start": first["start"],
        "end": last["end"],
        "location": first["location"],
        "details": details,
        "google_url": google_link(title, first["start"], last["end"], details, first["location"]),
    }


async def calendar(db: AsyncSession, j: Journey) -> dict[str, Any]:
    data = await events(db, j)
    evs = data["events"]
    for e in evs:
        e["google_url"] = google_link(e["title"], e["start"], e["end"], e["details"], e["location"])
    total = len(evs) + len(data["left_out"])
    return {
        "journey_id": j.id,
        "is_demo": j.is_demo,
        "events": evs,
        "left_out": data["left_out"],
        "whole_journey": whole_journey(j, evs, await city_names(db)),
        "all_confirmed": total > 0 and not data["left_out"],
        "reminder_choices": list(ALLOWED_REMINDERS),
        "default_reminders": list(DEFAULT_REMINDERS),
    }


ICS_ESCAPES = {"\\": "\\\\", ";": "\\;", ",": "\\,", "\n": "\\n"}


def _esc(s: str) -> str:
    return "".join(ICS_ESCAPES.get(ch, ch) for ch in s)


def _fold(line: str) -> str:
    out, cur = [], line
    while len(cur.encode()) > 74:
        cut = 74
        while len(cur[:cut].encode()) > 74:
            cut -= 1
        out.append(cur[:cut])
        cur = " " + cur[cut:]
    out.append(cur)
    return "\r\n".join(out)


def to_ics(evs: list[dict[str, Any]], reminders: list[int], now: datetime | None = None) -> str:
    """RFC 5545 calendar of confirmed legs. UID = leg id (re-import updates), SEQUENCE = leg version."""
    stamp = _utc(now or clock.now())
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MargDarshak//Tickets//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for e in evs:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e['leg_id']}@margdarshak",
            f"SEQUENCE:{int(e.get('version') or 0)}",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_utc(e['start'])}",
            f"DTEND:{_utc(e['end'])}",
            _fold(f"SUMMARY:{_esc(e['title'])}"),
            _fold(f"LOCATION:{_esc(e['location'])}"),
            _fold(f"DESCRIPTION:{_esc(e['details'])}"),
            "STATUS:CONFIRMED",
            "TRANSP:OPAQUE",
        ]
        for m in sorted(set(reminders)):
            lines += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                _fold(f"DESCRIPTION:{_esc(e['title'])}"),
                f"TRIGGER:-PT{m}M",
                "END:VALARM",
            ]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
