"""§13.3 P2: trains (snapshot labels, D-1 boarding, distance), road estimate, sim bus, demo isolation."""

from __future__ import annotations

from datetime import date, datetime, time

import pytest

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import LegQuery, LocationRef
from app.providers.base import DemoIsolationError
from app.providers.buses.road_estimate import RoadEstimateAdapter
from app.providers.registry import Registry
from app.providers.simulated import bus_inventory
from app.providers.simulated.bus_inventory import SimBusAdapter
from app.providers.simulated.ledger import MemoryLedger
from app.providers.stores import MemoryCache, MemoryQuota
from app.providers.trains.datameet import DatameetTrainsAdapter, MemoryTimetable
from app.route_engine.timetable import IST, StopRow

D = date(2027, 1, 15)
DDN = LocationRef(id="city:dehradun", kind="city", name="Dehradun", lat=30.3165, lon=78.0322)
DEL = LocationRef(id="city:delhi", kind="city", name="Delhi", lat=28.6139, lon=77.2090)
BOM = LocationRef(id="city:mumbai", kind="city", name="Mumbai", lat=19.0760, lon=72.8777)


def q(mode, o=DDN, d=DEL, demo=True, **kw) -> LegQuery:
    return LegQuery(mode=mode, origin=o, destination=d, date=D, is_demo=demo, **kw)


def stop(num, seq, st, arr, dep, off=0, km=None, name="Shatabdi", classes=("CC", "EC")):
    t = lambda s: time.fromisoformat(s) if s else None  # noqa: E731
    return StopRow(num, name, "SHATABDI", classes, None, 2016, seq, st, t(arr), t(dep), off, km)


TIMETABLE = MemoryTimetable(
    {
        "12018": [
            stop("12018", 1, "stn:DDN", None, "17:00", km=0),
            stop("12018", 2, "stn:HW", "17:50", "17:55", km=52),
            stop("12018", 3, "stn:NDLS", "22:45", None, km=302),
        ],
        "19019": [  # left its origin the day before: boards DDN on D at 01:00 (day_offset 1)
            stop("19019", 1, "stn:BDTS", None, "21:00", name="Express", classes=("SL", "3A")),
            stop("19019", 2, "stn:DDN", "00:50", "01:00", off=1, name="Express", classes=("SL", "3A")),
            stop("19019", 3, "stn:DLI", "07:30", None, off=1, name="Express", classes=("SL", "3A")),
        ],
    },
    {"stn:DDN": (30.3165, 78.0322), "stn:NDLS": (28.6430, 77.2194), "stn:DLI": (28.6610, 77.2280)},
)


async def test_datameet_labels_and_handoff():
    a = DatameetTrainsAdapter(TIMETABLE)
    r = await a.search(q(Mode.TRAIN, origin_points=("stn:DDN",), destination_points=("stn:NDLS", "stn:DLI")))
    assert r.provenance == Provenance.STATIC and len(r.real_options) == 2
    early, shatabdi = r.real_options
    assert early.service_id == "19019" and early.depart_at == datetime(2027, 1, 15, 1, 0, tzinfo=IST)
    assert shatabdi.distance_km == 302.0  # per-stop distance preferred
    assert early.distance_km == pytest.approx(round(203.2 * 1.25, 1), abs=15)  # haversine × 1.25 (D-009)
    for o in r.real_options:
        p = o.provenance
        assert p.schedule.label == Provenance.STATIC and p.schedule.note == "Timetable snapshot (2016)"
        assert p.price.label == Provenance.ESTIMATED and not o.price.is_exact
        assert p.availability.label == Provenance.UNAVAILABLE and p.booking.label == Provenance.HANDOFF
        assert o.booking_mode == BookingMode.HANDOFF and "irctc" in o.handoff_url
        assert o.attributes.running_days_verified is False  # D-006: no running days in dataset
    assert [c.code for c in shatabdi.classes] == ["CC", "EC"]


async def test_datameet_no_station_is_unavailable():
    r = await DatameetTrainsAdapter(TIMETABLE).search(q(Mode.TRAIN))
    assert r.provenance == Provenance.UNAVAILABLE and not r.real_options


async def test_road_estimate_is_flexible_and_estimated():
    r = await RoadEstimateAdapter().search(q(Mode.BUS, destination_points=("busp:delhi-isbt",)))
    (o,) = r.real_options
    assert o.is_flexible and o.depart_at is None
    assert (
        o.provenance.schedule.label == Provenance.ESTIMATED
        and o.provenance.booking.label == Provenance.HANDOFF
    )
    assert o.price.min_minor < o.price.max_minor
    assert o.attributes.operator_name.value is None and o.attributes.ac.provenance == Provenance.UNAVAILABLE
    assert o.to_loc == "busp:delhi-isbt" and not o.is_simulated


async def test_sim_bus_deterministic_and_plausible():
    a = SimBusAdapter(MemoryLedger())
    r1, r2 = await a.search(q(Mode.BUS)), await a.search(q(Mode.BUS))
    assert r1.real_options == [] and 6 <= len(r1.simulated_options) <= 12
    assert r1.simulated_options == r2.simulated_options  # same seed, same output
    for o in r1.simulated_options:
        at = o.attributes
        assert o.is_simulated and o.booking_mode == BookingMode.SIMULATED
        assert all(t.label == Provenance.SIMULATED for t in o.provenance.facets())
        assert "(demo)" in at.operator_name.value
        if at.coach_make.value in ("volvo", "scania", "mercedes_benz"):
            assert at.ac.value is True and at.multi_axle.value is True
        seats = at.seat_map.value.seats
        assert at.seats_available.value == sum(s.available for s in seats)
        if "sleeper" not in at.seat_types.value:
            assert at.berth_types.value is None
        assert {s.seat_type for s in seats} == set(at.seat_types.value)


async def test_sim_bus_other_date_differs_and_off_corridor_empty():
    a = SimBusAdapter(MemoryLedger())
    other = await a.search(q(Mode.BUS).model_copy(update={"date": date(2027, 1, 16)}))
    base = await a.search(q(Mode.BUS))
    assert [o.depart_at.time() for o in other.simulated_options] != [
        o.depart_at.time() for o in base.simulated_options
    ]
    none = await a.search(q(Mode.BUS, o=DDN, d=BOM))
    assert none.simulated_options == []


async def test_ledger_bookings_reduce_seats():
    base = bus_inventory.generate(q(Mode.BUS))
    sid = base[0].service_id
    ledger = MemoryLedger(
        [
            {
                "provider_id": "sim_bus",
                "operation": "book",
                "status": "CONFIRMED",
                "supplier_ref": "S1",
                "payload": {"service_id": sid, "passengers": 2},
            },
            {
                "provider_id": "sim_bus",
                "operation": "book",
                "status": "CONFIRMED",
                "supplier_ref": "S2",
                "payload": {"service_id": sid, "passengers": 1},
            },
            {
                "provider_id": "sim_bus",
                "operation": "cancel",
                "status": "CANCELLED",
                "supplier_ref": "S2",
                "payload": {},
            },
        ]
    )
    r = await SimBusAdapter(ledger).search(q(Mode.BUS))
    assert (
        r.simulated_options[0].attributes.seats_available.value
        == base[0].attributes.seats_available.value - 2
    )
    assert r.simulated_options[1] == base[1]


async def test_sim_adapter_refuses_live():
    with pytest.raises(DemoIsolationError):
        await SimBusAdapter(MemoryLedger()).search(q(Mode.BUS, demo=False))


def _registry() -> Registry:
    return Registry(cache=MemoryCache(), quota=MemoryQuota(), timetable=TIMETABLE, ledger=MemoryLedger())


def test_registry_excludes_sim_when_live(monkeypatch):
    built = []
    reg = _registry()
    orig = reg.sim_factories["sim_bus"]
    reg.sim_factories["sim_bus"] = lambda: built.append(1) or orig()
    for mode in (Mode.FLIGHT, Mode.TRAIN, Mode.BUS):
        assert not any(getattr(a, "is_simulated", False) for a in reg.for_search(mode, is_demo=False))
    assert built == []  # never constructed in Live Mode
    demo_bus = reg.for_search(Mode.BUS, is_demo=True)
    assert [a.id for a in demo_bus] == ["road_estimate", "bus_handoff", "sim_bus"] and built == [1]


def test_registry_mirror_rows():
    rows = {r["id"]: r for r in _registry().mirror_rows()}
    assert set(rows) == {
        "ignav",
        "serpapi_flights",
        "datameet_trains",
        "road_estimate",
        "bus_handoff",
        "osm_hotels",
        "stay_handoff",
        "serpapi_hotels",
        "sim_bus",
        "sim_rooms",
        "sim_supplier",
    }
    assert rows["sim_bus"]["is_simulated"] and not rows["ignav"]["is_simulated"]
    assert rows["ignav"]["capabilities"] == ["SEARCH", "HANDOFF"]
    assert rows["stay_handoff"]["capabilities"] == ["HANDOFF"] and not rows["stay_handoff"]["is_simulated"]


def test_for_booking_routes_and_isolation():
    reg = _registry()
    assert (
        reg.for_booking(booking_mode="SIMULATED", offer_provider_id="ignav", is_demo=True).id
        == "sim_supplier"
    )
    assert (
        reg.for_booking(booking_mode="SIMULATED", offer_provider_id="sim_bus", is_demo=True).id == "sim_bus"
    )
    assert reg.for_booking(booking_mode="HANDOFF", offer_provider_id="ignav", is_demo=False) is None
    with pytest.raises(DemoIsolationError):
        reg.for_booking(booking_mode="SIMULATED", offer_provider_id="sim_bus", is_demo=False)
