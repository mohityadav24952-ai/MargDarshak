"""§13.3 P2 engine: DDN→BLR in Demo gives ≥3 ranked options; Live has zero simulated; budgets; failures."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, time

import pytest

from app.domain.enums import Mode, Provenance
from app.domain.models import Passengers, TripRequirements
from app.providers.base import ProviderTimeout, SearchResult
from app.providers.flights.common import flight_option
from app.providers.registry import Registry
from app.providers.simulated.ledger import MemoryLedger
from app.providers.stores import MemoryCache, MemoryQuota
from app.providers.trains.datameet import MemoryTimetable
from app.route_engine import engine
from app.route_engine.engine import RefData
from app.route_engine.timetable import IST, StopRow
from tests.helpers import reference_rows

D = date(2027, 1, 15)
NOW = datetime(2027, 1, 10, 9, 0, tzinfo=IST)


@pytest.fixture(scope="module")
def ref() -> RefData:
    return RefData.from_rows(reference_rows())


class FakeFlights:
    """Cached real-shaped flights on DEL→BLR only (the warmed corridor); nothing else."""

    id = "flights"

    def __init__(self):
        self.calls = []

    async def search(self, q):
        self.calls.append((q.origin.id, q.destination.id, q.date))
        if (q.origin.id, q.destination.id) != ("city:delhi", "city:bengaluru"):
            return SearchResult(provenance=Provenance.UNAVAILABLE, note="no cached prices")
        out = []
        for h, price in ((18, 5400), (20, 4900), (6, 6100)):
            dep = datetime.combine(q.date, time(h, 30), tzinfo=IST)
            out.append(
                flight_option(
                    provider="ignav",
                    q=q,
                    from_code="DEL",
                    to_code="BLR",
                    dep=dep,
                    arr=dep.replace(hour=(h + 2) % 24, minute=50) if h < 21 else dep,
                    duration=170,
                    airline="IndiGo",
                    flight_numbers=[f"6E{h}0"],
                    price_minor=price * 100,
                    label=Provenance.CACHED,
                    fetched_at=NOW,
                    handoff_url=None,
                )
            )
        return SearchResult(real_options=out, provenance=Provenance.CACHED, fetched_at=NOW)


def stop(seq, st, arr, dep, km):
    t = lambda s: time.fromisoformat(s) if s else None  # noqa: E731
    return StopRow(
        "12018", "Dehradun Shatabdi", "SHATABDI", ("CC", "EC"), None, 2016, seq, st, t(arr), t(dep), 0, km
    )


TT = MemoryTimetable(
    {
        "12018": [
            stop(1, "stn:DDN", None, "05:00", 0),
            stop(2, "stn:HW", "05:50", "05:55", 52),
            stop(3, "stn:NDLS", "10:45", None, 302),
        ]
    },
    {},
)


def registry(flights=None) -> Registry:
    r = Registry(cache=MemoryCache(), quota=MemoryQuota(), timetable=TT, ledger=MemoryLedger())
    r.flight_search = flights or FakeFlights()
    return r


def req(**kw) -> TripRequirements:
    base = dict(
        origin_id="city:dehradun",
        destination_id="city:bengaluru",
        depart_date=D,
        passengers=Passengers(adults=1),
    )
    base.update(kw)
    return TripRequirements(**base)


async def test_demo_ddn_blr_three_options_with_sim(ref):
    progress = []
    res = await engine.search(req(), ref, registry(), is_demo=True, now=NOW, progress=progress.append)
    its = res.itineraries
    assert len(its) >= 3
    assert its[0].label == "recommended"
    assert any(it.contains_simulated for it in its)
    assert all(it.legs[-1].to_city == "city:bengaluru" for it in its)
    assert progress and progress[-1]["done"] == progress[-1]["total"] - res.stats["not_searched"]
    for it in its:  # connections respect buffers
        for t in it.transfers:
            assert t.margin_min >= 0


async def test_live_has_zero_simulated(ref):
    res = await engine.search(req(), ref, registry(), is_demo=False, now=NOW)
    assert res.itineraries, "real options (train/road + cached flight) still combine in Live Mode"
    for it in res.itineraries:
        assert not it.contains_simulated
        assert all(f.label != Provenance.SIMULATED for leg in it.legs for f in leg.provenance.facets())
    assert all(not r.simulated for r in res.segments.values())


async def test_lookup_budget_marks_not_searched(ref):
    reg = registry()
    keys = engine.plan_lookups(
        __import__("app.route_engine.templates", fromlist=["build"]).build(
            ref.cities["city:dehradun"], ref.cities["city:bengaluru"], list(ref.cities.values()), set(Mode)
        ),
        D,
    )
    out = await engine.run_lookups(keys, ref, reg, True, 1, max_lookups=3)
    assert sum(not r.searched for r in out.values()) == len(keys) - 3
    assert all(r.notes == ["not searched: time budget"] for r in out.values() if not r.searched)


async def test_time_budget_and_failing_provider(ref):
    class Slow:
        id = "flights"

        async def search(self, q):
            await asyncio.sleep(5)

    class Broken:
        id = "flights"

        async def search(self, q):
            raise ProviderTimeout("x")

    out = await engine.run_lookups(
        [(Mode.FLIGHT, "city:delhi", "city:bengaluru", D)], ref, registry(Slow()), True, 1, budget_s=0.05
    )
    assert next(iter(out.values())).status == "NOT_SEARCHED"
    res = await engine.search(req(), ref, registry(Broken()), is_demo=True, now=NOW)
    flight_seg = res.segments[(Mode.FLIGHT, "city:delhi", "city:bengaluru", D)]
    assert flight_seg.status == "EMPTY" and "flights unavailable (ProviderTimeout)" in flight_seg.notes
    assert res.itineraries == []  # no train/bus reaches Bengaluru in this fixture: nothing is invented
    short = await engine.search(
        req(destination_id="city:delhi"), ref, registry(Broken()), is_demo=False, now=NOW
    )
    assert short.itineraries and {leg.mode for it in short.itineraries for leg in it.legs} <= {
        Mode.TRAIN,
        Mode.BUS,
    }


def test_egress_and_transfer(ref):
    m, prov = ref.transfer("stn:NDLS", "apt:DEL")
    assert m > 20 and prov == Provenance.ESTIMATED
    assert ref.egress("apt:BLR") > ref.egress("stn:SBC")  # Bengaluru airport is far from the centre
    assert ref.egress("city:delhi") == 0
