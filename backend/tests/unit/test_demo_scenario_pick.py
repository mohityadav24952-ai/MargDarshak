"""D-042 (no database): a scenario finds its simulated option even when ranking gave that route shape's card to
another option, and scenario searches never call a live flight API."""

from __future__ import annotations

from app.domain.enums import Mode
from app.domain.models import Passengers
from app.providers.base import SearchResult
from app.providers.flights.search import FlightSearch
from app.providers.stores import MemoryCache, MemoryQuota
from app.route_engine import engine
from app.services import demo_service
from tests.unit.route_engine.test_engine import NOW, ref, registry, req  # noqa: F401  (ref is a fixture)


async def test_simulated_option_found_beyond_the_cards(ref):  # noqa: F811
    want = {"modes": ["BUS", "FLIGHT"], "first_leg_simulated": True}
    r = req(passengers=Passengers(adults=1))
    res = await engine.search(r, ref, registry(), is_demo=True, now=NOW)
    # Drop every card that fits, as when the road estimate wins the shape's card.
    res.itineraries = [it for it in res.itineraries if not demo_service._it_matches(it, want)]
    cards, hit = demo_service.pick_option(res, r, want)
    assert hit is not None and hit in cards and cards[-1] is hit
    assert hit.legs[0].is_simulated and [str(x.mode) for x in hit.legs] == ["BUS", "FLIGHT"]
    assert hit.label == "alternative" and any(x["code"] == "CONTAINS_SIMULATED_LEG" for x in hit.reasons)


async def test_no_match_returns_none_and_unchanged_cards(ref):  # noqa: F811
    r = req(passengers=Passengers(adults=1))
    res = await engine.search(r, ref, registry(), is_demo=True, now=NOW)
    before = list(res.itineraries)
    cards, hit = demo_service.pick_option(res, r, {"modes": ["FLIGHT", "FLIGHT", "FLIGHT", "FLIGHT"]})
    assert hit is None and cards == before


class _Adapter:
    def __init__(self, aid):
        self.id, self.display_name, self.calls = aid, aid, 0

    def configured(self):
        return True

    async def fetch(self, *a):
        self.calls += 1
        raise AssertionError("live call")


async def test_cache_only_flight_search_makes_no_live_call(ref):  # noqa: F811
    ign, serp = _Adapter("ignav"), _Adapter("serpapi_flights")
    fs = FlightSearch(ign, serp, MemoryCache(), MemoryQuota())
    reg = registry(fs)
    only = demo_service._cache_only(reg)
    assert only.flight_search.allow_live is False and fs.allow_live is True, (
        "the shared registry is unchanged"
    )
    q = ref.leg_query(Mode.FLIGHT, "city:delhi", "city:mumbai", NOW.date(), False, 1)
    out: SearchResult = await only.flight_search.search(q)
    assert ign.calls == serp.calls == 0
    assert out.real_options == [] and "cached prices only" in (out.note or "")
