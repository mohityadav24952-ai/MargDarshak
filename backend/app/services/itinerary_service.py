"""Unified itinerary (§9.2, P7): outbound + linked return journey, one entry per active leg, provenance copied
unchanged into JSON and into each .ics event description. Simulated bookings say so in the .ics too."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import Booking, Journey
from app.repositories import journeys as jrepo
from app.services import search_service

LABELS = {
    "LIVE": "Live",
    "CACHED": "Cached",
    "STATIC": "Timetable/static",
    "ESTIMATED": "Estimated",
    "SIMULATED": "Simulation",
    "HANDOFF": "Book on supplier site",
    "UNAVAILABLE": "Unavailable",
}


async def _entries(db: AsyncSession, j: Journey, direction: str) -> list[dict[str, Any]]:
    legs = await jrepo.legs(db, j.id, active_only=True)
    out = []
    for x in legs:
        b = await db.get(Booking, x.active_booking_id) if x.active_booking_id else None
        snap = x.offer_snapshot or {}
        out.append(
            {
                "journey_id": j.id,
                "direction": direction,
                "is_demo": j.is_demo,
                "seq": x.seq,
                "kind": x.kind,
                "mode": x.mode,
                "title": snap.get("service_name") or x.mode.title(),
                "from_city": snap.get("from_city"),
                "to_city": snap.get("to_city"),
                "start": x.depart_at,
                "end": x.arrive_at,
                "status": x.status,
                "provenance": x.provenance or {},
                "booking": None
                if b is None
                else {
                    "status": b.status,
                    "supplier_ref": b.supplier_ref,
                    "confirmation_source": b.confirmation_source,
                    "is_demo_booking": b.confirmation_source == "SIMULATED",
                },
                "property": snap.get("property"),
                "handoff_url": x.handoff_url,
            }
        )
    return out


async def build(db: AsyncSession, j: Journey) -> dict[str, Any]:
    entries = await _entries(db, j, "outbound" if j.parent_journey_id is None else "return")
    linked = []
    names = await search_service.city_names(db)
    for c in await jrepo.children(db, j.id):
        if c.session_id == j.session_id:
            linked.append({"id": c.id, "title": search_service.humanize_place_ids(c.title, names)})
            entries += await _entries(db, c, "return")
    if j.parent_journey_id:
        parent = await db.get(Journey, j.parent_journey_id)
        if parent and parent.session_id == j.session_id:
            linked.append({"id": parent.id, "title": search_service.humanize_place_ids(parent.title, names)})
            entries = await _entries(db, parent, "outbound") + entries
    entries.sort(key=lambda e: e["start"] or datetime.max.replace(tzinfo=UTC))
    return {
        "journey_id": j.id,
        "title": search_service.humanize_place_ids(j.title, names),
        "is_demo": j.is_demo,
        "linked_journeys": linked,
        "entries": entries,
        "generated_at": clock.now(),
    }


def _ics_dt(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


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


def to_ics(data: dict[str, Any]) -> str:
    """RFC 5545 calendar. No traveller names in it (it may be shared)."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MargDarshak//Itinerary//EN", "CALSCALE:GREGORIAN"]
    stamp = _ics_dt(data["generated_at"])
    for e in data["entries"]:
        if not e["start"]:
            continue
        prov = e["provenance"] or {}
        facts = [
            f"{k}: {LABELS.get((v or {}).get('label'), (v or {}).get('label'))}" for k, v in prov.items() if v
        ]
        desc = [f"Status: {e['status']}", "Data: " + "; ".join(facts)]
        if e["booking"]:
            src = e["booking"]["confirmation_source"]
            desc.append(
                f"Booking: {e['booking']['status']} ({src}) ref {e['booking']['supplier_ref'] or 'n/a'}"
            )
            if e["booking"]["is_demo_booking"]:
                desc.append("Demo booking, no ticket issued.")
        if e["is_demo"]:
            desc.append("Simulation: this journey was planned in Demo Mode.")
        if e["handoff_url"]:
            desc.append(f"Book/manage: {e['handoff_url']}")
        summary = f"{'[Demo] ' if e['is_demo'] else ''}{e['title']}"
        if e["kind"] == "transport":
            summary += f" · {search_service.place_label({}, e['from_city'])} → {search_service.place_label({}, e['to_city'])}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e['journey_id']}-{e['seq']}@margdarshak",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_ics_dt(e['start'])}",
            f"DTEND:{_ics_dt(e['end'] or e['start'])}",
            _fold(f"SUMMARY:{_esc(summary)}"),
            _fold(f"DESCRIPTION:{_esc(chr(10).join(desc))}"),
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
