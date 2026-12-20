"""D-042: every packaged Demo scenario starts on its own corridor and runs its scripted workflow (needs
TEST_DATABASE_URL).

Before D-042 the scenario date was the earliest cached flight date of *any* route, so a corridor often got a day on
which its own flights were not cached and the start failed with NO_MATCHING_OPTION; ranking also kept only one card
per route shape, hiding the simulated bus a scenario needs. Each scenario is run twice: with cached flight prices
for its corridor, and with none (the fallback option, a timetabled train booked through the simulator). The
assertions check the resulting journey state, not just the status code.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

import pytest

from app import clock
from app.domain.enums import Provenance
from app.providers import registry as registry_mod
from app.providers.base import SearchResult
from app.providers.flights.common import flight_option
from app.providers.registry import Registry
from app.providers.simulated.faults import DbFaults
from app.providers.simulated.ledger import MemoryLedger
from app.providers.stores import MemoryCache, MemoryQuota
from app.providers.trains.datameet import MemoryTimetable
from app.route_engine.engine import RefData
from app.route_engine.timetable import IST, StopRow
from app.services import demo_service, search_service
from tests.api.test_p2_search import ik
from tests.api.test_p3_booking import _settle
from tests.conftest import requires_db
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import TT

pytestmark = requires_db

FLIGHTS = {
    ("city:delhi", "city:bengaluru"): ("DEL", "BLR", 170),
    ("city:delhi", "city:mumbai"): ("DEL", "BOM", 135),
}


class CorridorFlights:
    """Cached, real-shaped flights on the two demo flight corridors only."""

    id = "flights"
    allow_live = True

    async def search(self, q):
        hit = FLIGHTS.get((q.origin.id, q.destination.id))
        if hit is None:
            return SearchResult(provenance=Provenance.UNAVAILABLE, note="no cached prices")
        a, b, dur = hit
        out = []
        for h, price in ((14, 5400), (18, 4900), (20, 6100)):
            dep = datetime.combine(q.date, time(h, 30), tzinfo=IST)
            out.append(
                flight_option(
                    provider="ignav",
                    q=q,
                    from_code=a,
                    to_code=b,
                    dep=dep,
                    arr=dep + timedelta(minutes=dur),
                    duration=dur,
                    airline="IndiGo",
                    flight_numbers=[f"6E{h}1"],
                    price_minor=price * 100,
                    label=Provenance.CACHED,
                    fetched_at=clock.now(),
                    handoff_url=None,
                )
            )
        return SearchResult(real_options=out, provenance=Provenance.CACHED, fetched_at=clock.now())


def _stop(no, name, seq, st, arr, dep, day, km):
    t = lambda s: time.fromisoformat(s) if s else None  # noqa: E731
    return StopRow(no, name, "RAJDHANI", ("3A", "2A"), None, 2016, seq, st, t(arr), t(dep), day, km)


# The unit-test Shatabdi (Dehradun → Delhi) plus two long-distance trains for the fallback routes.
TIMETABLE = MemoryTimetable(
    {
        **TT._stops,
        "22692": [
            _stop("22692", "Bengaluru Rajdhani", 1, "stn:NDLS", None, "19:50", 0, 0),
            _stop("22692", "Bengaluru Rajdhani", 2, "stn:SBC", "05:20", None, 2, 2365),
        ],
        "12952": [
            _stop("12952", "Mumbai Rajdhani", 1, "stn:NDLS", None, "16:55", 0, 0),
            _stop("12952", "Mumbai Rajdhani", 2, "stn:BCT", "08:35", None, 1, 1386),
        ],
    },
    {},
)

SCENARIOS = {s["id"]: s for s in demo_service.scenarios_from_yaml()}


@pytest.fixture(autouse=True)
def _inventory(seeded, monkeypatch):
    # scenario faults are armed in demo_faults by start_scenario, so the simulators read DbFaults
    reg = Registry(
        cache=MemoryCache(),
        quota=MemoryQuota(),
        timetable=TIMETABLE,
        ledger=MemoryLedger(),
        faults=DbFaults(),
    )
    reg.flight_search = CorridorFlights()
    registry_mod.set_registry(reg)
    search_service.set_ref(RefData.from_rows(reference_rows()))
    clock.freeze(clock.now().replace(year=2027, month=1, day=10, hour=9))
    yield reg
    registry_mod.set_registry(None)
    search_service.set_ref(None)


def _cache(monkeypatch, cached: bool):
    """With `cached`, the corridor's flight prices are cached for +7 days; without, nothing is cached."""

    async def dates(db, ref, cor, today):
        return [today + timedelta(days=7)] if cached and cor.get("flight_segments") else []

    monkeypatch.setattr(demo_service, "corridor_flight_dates", dates)


async def _start(client, h, sid: str) -> dict:
    r = await client.post(f"/api/v1/demo/scenarios/{sid}/start", headers={**h, **ik()})
    assert r.status_code == 201, r.text
    return r.json()


def _expected(sid: str, cached: bool) -> tuple[list[str], bool]:
    setup = SCENARIOS[sid]["setup"]
    needs_flight = "FLIGHT" in setup["option"]["modes"]
    if cached or not needs_flight:
        return setup["option"]["modes"], False
    return setup["fallback_option"]["modes"], True


def _transport(j: dict) -> list[dict]:
    return sorted((x for x in j["legs"] if x["is_active"] and x["mode"] != "HOTEL"), key=lambda x: x["seq"])


def _leg(j: dict, seq: int) -> dict:
    return next(x for x in j["legs"] if x["is_active"] and x["seq"] == seq)


async def test_every_flight_scenario_has_a_fallback():
    for s in SCENARIOS.values():
        if "FLIGHT" in s["setup"]["option"]["modes"]:
            fb = s["setup"].get("fallback_option")
            assert fb and "FLIGHT" not in fb["modes"], s["id"]
            assert len(fb["modes"]) == len(s["setup"]["option"]["modes"]), (
                "fault leg numbers must keep meaning"
            )


@pytest.mark.parametrize("cached", [True, False], ids=["cached-flights", "no-flight-cache"])
@pytest.mark.parametrize("sid", list(SCENARIOS))
async def test_scenario_starts_with_its_scripted_option(client, session_headers, monkeypatch, sid, cached):
    _cache(monkeypatch, cached)
    h = session_headers
    j = await _start(client, h, sid)
    modes, fallback = _expected(sid, cached)
    legs = _transport(j)
    assert [x["mode"] for x in legs] == modes
    assert j["is_demo"] is True
    assert all(x["booking_mode"] == "SIMULATED" for x in legs), "demo legs book through the simulator"
    if SCENARIOS[sid]["setup"]["option"].get("first_leg_simulated"):
        assert legs[0]["is_simulated"] is True
    for seq in SCENARIOS[sid]["setup"].get("prebook_legs", []):
        if any(x["seq"] == seq for x in legs):
            assert _leg(j, seq)["status"] == "CONFIRMED", f"pre-booked leg {seq}"
    evs = (await client.get(f"/api/v1/journeys/{j['id']}/events", headers=h)).json()["events"]
    started = next(e for e in evs if e["type"] == "DEMO_SCENARIO_STARTED")
    assert bool(started["payload"].get("fallback")) is fallback
    if fallback:
        assert "fallback" in started["payload"]["reason"]


@pytest.mark.parametrize("cached", [True, False], ids=["cached-flights", "no-flight-cache"])
async def test_lost_confirmation_reconciles_to_exactly_one_booking(
    client, session_headers, monkeypatch, _inventory, cached
):
    _cache(monkeypatch, cached)
    h = session_headers
    j = await _start(client, h, "lost-confirmation")
    leg = _leg(j, 1)
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"], advance=timedelta(seconds=5))
    assert _leg(j, 1)["status"] == "CONFIRMED"
    books = [r for r in _inventory.ledger.rows if r["operation"] == "book"]
    assert len(books) == 1, "the timed-out call was reconciled, not repeated"


@pytest.mark.parametrize("cached", [True, False], ids=["cached-flights", "no-flight-cache"])
async def test_bus_sold_out_opens_recovery(client, session_headers, monkeypatch, cached):
    _cache(monkeypatch, cached)
    h = session_headers
    j = await _start(client, h, "bus-sold-out")
    assert _leg(j, 2)["status"] == "CONFIRMED"
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{_leg(j, 1)['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"])
    assert _leg(j, 1)["status"] == "FAILED"
    assert j["status"] == "RECOVERING" and j["open_recovery_case_id"]


@pytest.mark.parametrize("cached", [True, False], ids=["cached-flights", "no-flight-cache"])
async def test_bus_cancelled_after_confirmation(client, session_headers, monkeypatch, cached):
    _cache(monkeypatch, cached)
    h = session_headers
    j = await _start(client, h, "bus-cancelled-after-confirmation")
    assert _leg(j, 1)["status"] == "CONFIRMED" and _leg(j, 2)["status"] == "CONFIRMED"
    r = await client.post(
        f"/api/v1/demo/journeys/{j['id']}/legs/{_leg(j, 1)['id']}/disrupt", headers={**h, **ik()}
    )
    assert r.status_code == 200, r.text
    assert _leg(r.json(), 1)["status"] == "DISRUPTED"


async def test_price_jump_asks_for_approval(client, session_headers, monkeypatch):
    _cache(monkeypatch, False)
    h = session_headers
    j = await _start(client, h, "price-jump")
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{_leg(j, 1)['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"])
    assert any(a["kind"] == "PRICE_INCREASE" for a in j["pending_approvals"])
    assert _leg(j, 1)["status"] != "CONFIRMED", "no booking before the price change is approved"


async def test_corridor_dates_ignore_other_routes_cache(seeded):
    """The root cause of D-042: an earlier cached date on another route must not become this corridor's date."""
    from app.db import session_factory
    from app.providers.cache import DbCache

    now = clock.now()
    today = now.date()
    cache = DbCache()

    async def put(o, d, day, fetched=now):
        q = {"from": o, "to": d, "date": day.isoformat(), "pax": 1}
        await cache.put(f"t42:{o}:{d}:{day}", "serpapi_flights", q, {}, fetched, fetched + timedelta(days=7))

    await put("JAI", "BOM", today + timedelta(days=2))  # other route, earlier
    await put("DEL", "BOM", today + timedelta(days=5))  # the corridor
    await put(
        "DEL", "BOM", today + timedelta(days=3), fetched=now - timedelta(days=8)
    )  # too old to be served
    ref = RefData.from_rows(reference_rows())
    async with session_factory()() as db:
        got = await demo_service.corridor_flight_dates(db, ref, demo_service.corridors()["del-bom"], today)
    assert got == [today + timedelta(days=5)]
