"""sim_rooms (§11.3): 2–4 simulated room types attached to real OSM properties. Demo Mode only.

Deterministic per property + dates. The property facts stay STATIC OSM data; every offer value is SIMULATED.
Booking goes through SimCore (sim_ledger only).
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, time

from app.domain.enums import Mode, Provenance
from app.providers.base import Capability, DemoIsolationError, ProviderAdapter
from app.providers.hotels.osm import Property
from app.providers.simulated.faults import FaultStore
from app.providers.simulated.ledger import Ledger
from app.providers.simulated.supplier import BOOKING_CAPS, SimCore
from app.route_engine.timetable import IST

PROVIDER_ID = "sim_rooms"
ROOMS = {
    "hotel": [
        ("Standard double", 2200),
        ("Deluxe double", 3400),
        ("Executive room", 4800),
        ("Family suite", 6500),
    ],
    "hostel": [("Bed in 6-bed dorm", 600), ("Bed in 4-bed dorm", 800), ("Private double", 1800)],
    "guest_house": [("Standard room", 1400), ("Garden room", 2000), ("Family room", 2800)],
    "motel": [("Standard room", 1600), ("Double room", 2200)],
}
POLICIES = [
    ("Free cancellation until 24 h before check-in", [(24, 0.0), (0, 1.0)]),
    ("50 % fee within 48 h of check-in", [(48, 0.0), (0, 0.5)]),
    ("Non-refundable (lowest price)", [(0, 1.0)]),
]


def _rng(*parts: str) -> random.Random:
    return random.Random(int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:16], 16))


def room_offers(p: Property, check_in: date, check_out: date) -> list[dict]:
    nights = (check_out - check_in).days
    if nights <= 0:
        return []
    rng = _rng(p.id, check_in.isoformat(), check_out.isoformat())
    catalogue = ROOMS.get(p.kind, ROOMS["hotel"])
    k = min(len(catalogue), rng.randint(2, 4))
    star = 1 + 0.15 * ((p.stars or 3) - 3)
    out = []
    for i, (name, base) in enumerate(catalogue[:k]):
        nightly = int(round(base * star * rng.uniform(0.85, 1.25) / 10)) * 10
        policy, rules = POLICIES[rng.randrange(len(POLICIES))]
        sid = f"simroom:{p.id}:{check_in.isoformat()}:{check_out.isoformat()}:{i}"
        out.append(
            {
                "offer_ref": hashlib.sha256(sid.encode()).hexdigest()[:24],
                "service_id": sid,
                "hotel_id": p.id,
                "room_name": name,
                "nights": nights,
                "price_per_night_minor": nightly * 100,
                "total_minor": nightly * 100 * nights,
                "policy": policy,
                "cancellation_rules": [
                    {"hours_before_departure": h, "fee_pct": f, "flat_fee_minor": 0} for h, f in rules
                ],
                "rooms_left": rng.randint(1, 6),
                "provenance": str(Provenance.SIMULATED),
                "label": "Demo room offer, not real",
            }
        )
    return out


def stay_offer_snapshot(p: Property, room: dict, check_in: date, check_out: date) -> dict:
    """LegOption-shaped snapshot for a hotel stay leg (kind 'stay')."""
    ci = datetime.combine(check_in, time(14, 0), tzinfo=IST)
    co = datetime.combine(check_out, time(11, 0), tzinfo=IST)
    sim = {"label": "SIMULATED", "source": PROVIDER_ID, "note": "Demo room offer, not real"}
    return {
        "option_ref": room["offer_ref"],
        "mode": "HOTEL",
        "offer_provider_id": PROVIDER_ID,
        "service_name": f"{p.name} · {room['room_name']}",
        "from_loc": p.city_id,
        "to_loc": p.city_id,
        "from_city": p.city_id,
        "to_city": p.city_id,
        "depart_at": ci.isoformat(),
        "arrive_at": co.isoformat(),
        "duration_min": int((co - ci).total_seconds() // 60),
        "price": {"min_minor": room["total_minor"], "max_minor": room["total_minor"], "currency": "INR"},
        "attributes": {
            "cancellation_rules": {"value": room["cancellation_rules"], "provenance": "SIMULATED"}
        },
        "provenance": {"schedule": sim, "price": sim, "availability": sim, "booking": sim},
        "property": {
            "id": p.id,
            "name": p.name,
            "kind": p.kind,
            "address": p.address,
            "lat": p.lat,
            "lon": p.lon,
        },
        "booking_mode": "SIMULATED",
        "is_simulated": True,
        "service_id": room["service_id"],
        "room": room,
    }


class SimRoomsAdapter(ProviderAdapter):
    id = PROVIDER_ID
    mode = Mode.HOTEL
    display_name = "Simulated hotel rooms (demo)"
    capabilities = BOOKING_CAPS | Capability.AVAILABILITY
    is_simulated = True
    default_provenance = Provenance.SIMULATED

    def __init__(self, ledger: Ledger, faults: FaultStore | None = None):
        self.core = SimCore(PROVIDER_ID, ledger, faults)

    def offers(self, p: Property, check_in: date, check_out: date, is_demo: bool) -> list[dict]:
        if not is_demo:
            raise DemoIsolationError("sim_rooms called outside Demo Mode")
        return room_offers(p, check_in, check_out)

    async def book(self, req):
        return await self.core.book(req)

    async def get_status(self, idempotency_key, supplier_ref):
        return await self.core.get_status(idempotency_key, supplier_ref)

    async def cancel(self, req):
        return await self.core.cancel(req)

    async def requote(self, req):
        return await self.core.requote(req)
