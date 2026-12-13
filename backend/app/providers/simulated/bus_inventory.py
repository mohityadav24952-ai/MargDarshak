"""sim_bus: deterministic simulated bus inventory for demo corridors (§11.3). Demo Mode only.

Seed = corridor + date, so the same query gives the same base output. 6–12 departures per day across the
fictional operators in sim_operators.yaml (D-003 #1), with plausible attribute combinations only:
Volvo/Scania/Mercedes-Benz coaches are multi-axle and AC; non-AC coaches use standard makes.
Seats available = generated capacity − confirmed sim_ledger bookings. Every value is SIMULATED.
Booking (QUOTE/BOOK/STATUS/CANCEL) runs through SimCore against sim_ledger; a departure is sold out when
its generated free seats minus confirmed ledger bookings are fewer than the passengers.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from functools import lru_cache
from pathlib import Path

import yaml

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import (
    Attr,
    BusAttributes,
    FeeRule,
    LegOption,
    LegQuery,
    LocationRef,
    ProvenanceSet,
    Seat,
    SeatMap,
    StopPoint,
)
from app.domain.money import PriceRange, rupees
from app.providers.base import BookRequest, Capability, DemoIsolationError, ProviderAdapter, SearchResult
from app.providers.simulated.faults import FaultStore
from app.providers.simulated.ledger import Ledger, LedgerReader
from app.providers.simulated.supplier import BOOKING_CAPS, SimCore
from app.route_engine.geo import haversine_km, road_km
from app.route_engine.timetable import IST

SEEDS = Path(__file__).resolve().parents[3] / "data" / "seeds"
PROVIDER_ID = "sim_bus"
PREMIUM_MAKES = {"volvo", "scania", "mercedes_benz"}
AMENITIES = ["water bottle", "charging point", "reading light", "CCTV", "GPS tracking", "emergency exit"]
AC_AMENITIES = ["blanket", "pillow", "personal TV"]
TIER_FACTOR = {"standard": 1.0, "premium": 1.25, "luxury": 1.6}
SEAT_RATE = {"seater": 1.4, "semi_sleeper": 1.7, "sleeper": 2.0}  # ₹ per road km before tier/AC
CANCEL_RULES = {
    "standard": [(48, 0.10), (24, 0.25), (12, 0.50), (0, 1.0)],
    "premium": [(48, 0.10), (24, 0.20), (6, 0.50), (0, 1.0)],
    "luxury": [(24, 0.10), (12, 0.25), (4, 0.50), (0, 1.0)],
}


@dataclass(frozen=True)
class Operator:
    id: str
    name: str
    tier: str
    makes: tuple[str, ...]
    ac_only: bool


@lru_cache
def operators() -> tuple[Operator, ...]:
    raw = yaml.safe_load((SEEDS / "sim_operators.yaml").read_text(encoding="utf-8"))["operators"]
    return tuple(Operator(o["id"], o["name"], o["tier"], tuple(o["makes"]), bool(o["ac_only"])) for o in raw)


@lru_cache
def corridor_pairs() -> frozenset[tuple[str, str]]:
    raw = yaml.safe_load((SEEDS / "demo_corridors.yaml").read_text(encoding="utf-8"))["corridors"]
    pairs = set()
    for c in raw:
        for a, b in c.get("sim_bus_segments") or []:
            pairs |= {(a, b), (b, a)}  # both directions, so return trips (§4.12) also have demo buses
    return frozenset(pairs)


def _rng(*parts: str) -> random.Random:
    return random.Random(int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:16], 16))


def _seat_map(rng: random.Random, seat_types: list[str], layout: str, fare: dict[str, int]) -> list[Seat]:
    seats: list[Seat] = []

    def add(prefix, n, stype, deck, berth=None):
        for i in range(1, n + 1):
            seats.append(
                Seat(
                    seat_no=f"{prefix}{i}",
                    seat_type=stype,
                    deck=deck,
                    berth=berth(i) if berth else None,
                    price_minor=fare[stype],
                    available=True,
                )
            )

    if seat_types == ["sleeper"]:
        per_deck = 15 if layout == "2+1" else 10
        berth = (lambda i: "single" if i % 3 == 0 else "double") if layout == "2+1" else (lambda i: "single")
        add("L", per_deck, "sleeper", "lower", berth)
        add("U", per_deck, "sleeper", "upper", berth)
    elif seat_types == ["sleeper", "seater"]:
        add("S", 21, "seater", "lower")
        add("U", 15, "sleeper", "upper", lambda i: "single" if i % 3 == 0 else "double")
    elif seat_types == ["semi_sleeper"]:
        add("", 36, "semi_sleeper", "lower")
    else:
        add("", 40 if layout == "2+2" else 30, "seater", "lower")
    # seats already "sold" in the generated base inventory
    for idx in rng.sample(range(len(seats)), k=int(len(seats) * rng.uniform(0.1, 0.6))):
        seats[idx] = seats[idx].model_copy(update={"available": False})
    return seats


def _coach(rng: random.Random, op: Operator) -> tuple[str, bool, list[str], str]:
    make = rng.choice(op.makes)
    ac = True if (op.ac_only or make in PREMIUM_MAKES) else rng.random() < 0.5
    if make in PREMIUM_MAKES:
        seat_types = rng.choice([["sleeper"], ["sleeper"], ["semi_sleeper"], ["sleeper", "seater"]])
    else:
        seat_types = rng.choice([["seater"], ["sleeper"], ["sleeper", "seater"], ["semi_sleeper"]])
    if seat_types == ["sleeper"]:
        layout = "1+1" if op.tier == "luxury" else "2+1"
    elif seat_types == ["seater"]:
        layout = "2+2" if op.tier == "standard" else "2+1"
    else:
        layout = "2+1" if seat_types == ["sleeper", "seater"] else "2+2"
    return make, ac, seat_types, layout


def generate(q: LegQuery, booked: dict[str, int] | None = None) -> list[LegOption]:
    """Pure, deterministic generation for one corridor and date (booked: seats per service_id)."""
    a, b = q.origin.city, q.destination.city
    o, d = q.origin, q.destination
    if (a, b) not in corridor_pairs() or None in (o.lat, o.lon, d.lat, d.lon):
        return []
    km = road_km(haversine_km(o.lat, o.lon, d.lat, d.lon))
    rng = _rng(a, b, q.date.isoformat())
    n = rng.randint(6, 12)
    slots = sorted(rng.sample(range(5 * 4, 23 * 4 + 3), n))  # 15-min slots 05:00–23:30
    ops = operators()
    from_pt = next((p for p in q.origin_points if p.startswith("busp:")), o.id)
    to_pt = next((p for p in q.destination_points if p.startswith("busp:")), d.id)
    sim = Provenance.SIMULATED
    out = []
    for i, slot in enumerate(slots):
        op = ops[rng.randrange(len(ops))]
        make, ac, seat_types, layout = _coach(rng, op)
        dep = datetime.combine(q.date, time(slot // 4, (slot % 4) * 15), tzinfo=IST)
        dur = int(km / rng.uniform(40, 48) * 60) + rng.choice([0, 15, 30])
        arr = dep + timedelta(minutes=dur)
        factor = TIER_FACTOR[op.tier] * (1.0 if ac else 0.85)
        fare = {st: rupees(round(SEAT_RATE[st] * km * factor / 10) * 10) for st in SEAT_RATE}
        sid = f"simbus:{a}>{b}:{q.date.isoformat()}:{i:02d}"
        seats = _seat_map(rng, seat_types, layout, fare)
        for _ in range((booked or {}).get(sid, 0)):  # confirmed ledger bookings take free seats in order
            j = next((k for k, s in enumerate(seats) if s.available), None)
            if j is None:
                break
            seats[j] = seats[j].model_copy(update={"available": False})
        free = sum(s.available for s in seats)
        amen = rng.sample(AMENITIES, k=rng.randint(2, 5)) + (
            rng.sample(AC_AMENITIES, k=rng.randint(0, 2)) if ac else []
        )
        berths = sorted({s.berth for s in seats if s.berth})
        prices = [fare[st] for st in seat_types]
        sim_attr = lambda v: Attr(value=v, provenance=sim)  # noqa: E731
        attrs = BusAttributes(
            operator_id=sim_attr(op.id),
            operator_name=sim_attr(op.name),
            ac=sim_attr(ac),
            seat_types=sim_attr(seat_types),
            berth_types=sim_attr(berths) if berths else Attr.unknown(),
            layout=sim_attr(layout),
            coach_make=sim_attr(make),
            multi_axle=sim_attr(make in PREMIUM_MAKES),
            class_tier=sim_attr(op.tier),
            amenities=sim_attr(amen),
            boarding_points=sim_attr(
                [StopPoint(name=o.name, time=dep.strftime("%H:%M"), location_id=from_pt)]
            ),
            dropping_points=sim_attr(
                [StopPoint(name=d.name, time=arr.astimezone(IST).strftime("%H:%M"), location_id=to_pt)]
            ),
            seats_available=sim_attr(free),
            seat_map=sim_attr(SeatMap(seats=seats)),
            cancellation_rules=sim_attr(
                [FeeRule(hours_before_departure=h, fee_pct=p) for h, p in CANCEL_RULES[op.tier]]
            ),
        )
        kind = " + ".join(s.replace("_", "-") for s in seat_types)
        out.append(
            LegOption(
                option_ref=LegOption.make_ref(PROVIDER_ID, sid, dep),
                mode=Mode.BUS,
                offer_provider_id=PROVIDER_ID,
                service_name=f"{op.name} · {'AC' if ac else 'Non-AC'} {kind}",
                from_loc=from_pt,
                to_loc=to_pt,
                from_city=a,
                to_city=b,
                depart_at=dep,
                arrive_at=arr,
                duration_min=dur,
                price=PriceRange(min_minor=min(prices), max_minor=max(prices)),
                attributes=attrs,
                provenance=ProvenanceSet.uniform(sim, PROVIDER_ID, note="Demo inventory, not real"),
                booking_mode=BookingMode.SIMULATED,
                is_simulated=True,
                overnight=dep.hour >= 20 or arr.astimezone(IST).date() != dep.date(),
                distance_km=round(km, 1),
                service_id=sid,
            )
        )
    return out


def base_free_seats(service_id: str) -> int | None:
    """Free seats in the generated base inventory of one departure (before ledger bookings).

    Seat maps depend only on the seeded RNG sequence (corridor + date), not on coordinates, so the corridor
    is regenerated with placeholder coordinates just to replay that sequence.
    """
    try:
        _prefix, rest = service_id.split(":", 1)
        pair, d, _idx = rest.rsplit(":", 2)
        a, b = pair.split(">")
    except ValueError:
        return None
    from datetime import date as _date

    q = LegQuery(
        mode=Mode.BUS,
        origin=LocationRef(id=a, kind="city", name=a, lat=0.0, lon=0.0),
        destination=LocationRef(id=b, kind="city", name=b, lat=1.0, lon=1.0),
        date=_date.fromisoformat(d),
        is_demo=True,
    )
    for o in generate(q):
        if o.service_id == service_id:
            return o.attributes.seats_available.value
    return None


class SimBusAdapter(ProviderAdapter):
    id = PROVIDER_ID
    mode = Mode.BUS
    display_name = "Simulated buses (demo)"
    capabilities = Capability.SEARCH | BOOKING_CAPS
    is_simulated = True
    default_provenance = Provenance.SIMULATED

    def __init__(self, ledger: LedgerReader | Ledger, faults: FaultStore | None = None):
        self.ledger = ledger
        self.core = SimCore(PROVIDER_ID, ledger, faults, capacity=self._free)  # type: ignore[arg-type]

    async def _free(self, req: BookRequest) -> int | None:
        sid = req.offer.get("service_id") or ""
        base = base_free_seats(sid)
        if base is None:
            return 0  # unknown departure: never invent seats
        booked = (await self.ledger.booked_seats(PROVIDER_ID, [sid])).get(sid, 0)
        return base - booked

    async def book(self, req):
        return await self.core.book(req)

    async def get_status(self, idempotency_key, supplier_ref):
        return await self.core.get_status(idempotency_key, supplier_ref)

    async def cancel(self, req):
        return await self.core.cancel(req)

    async def requote(self, req):
        return await self.core.requote(req)

    @staticmethod
    def _guard(is_demo: bool) -> None:
        if not is_demo:
            raise DemoIsolationError("sim_bus called outside Demo Mode")

    async def search(self, q: LegQuery) -> SearchResult:
        self._guard(q.is_demo)
        base = generate(q)
        if not base:
            return SearchResult(provenance=Provenance.SIMULATED, note="no demo buses on this corridor")
        booked = await self.ledger.booked_seats(self.id, [o.service_id for o in base])
        opts = generate(q, booked) if booked else base
        if q.earliest_departure:
            opts = [x for x in opts if x.depart_at >= q.earliest_departure]
        return SearchResult(simulated_options=opts, provenance=Provenance.SIMULATED)
