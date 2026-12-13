"""§13.3 flight providers: doc-shaped fixtures (not recorded responses; Day-0 check pending, D-005), respx."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import respx

from app import clock
from app.config import get_settings
from app.domain.enums import Mode, Provenance
from app.domain.models import LegQuery, LocationRef
from app.providers import http
from app.providers.base import ProviderRejected, ProviderServerError, QuotaExhausted
from app.providers.flights import ignav, serpapi
from app.providers.flights.search import FlightSearch
from app.providers.stores import MemoryCache, MemoryQuota

FIX = Path(__file__).resolve().parents[2] / "fixtures"
IGNAV_URL = "https://ignav.com/api/fares/one-way"
LINKS_URL = "https://ignav.com/api/fares/booking-links"
SERP_URL = "https://serpapi.com/search.json"
T0 = datetime(2027, 1, 10, 6, 0, tzinfo=UTC)


def fx(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def query() -> LegQuery:
    return LegQuery(
        mode=Mode.FLIGHT,
        origin=LocationRef(id="dehradun", kind="city", name="Dehradun"),
        destination=LocationRef(id="bengaluru", kind="city", name="Bengaluru"),
        date=date(2027, 1, 15),
        origin_codes=("DED",),
        destination_codes=("BLR",),
    )


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ignav_api_key", "ik-test")
    monkeypatch.setattr(s, "serpapi_api_key", "sk-test")
    monkeypatch.setattr(s, "app_env", "development")
    monkeypatch.setattr(s, "ignav_dev_cap", 50)
    monkeypatch.setattr(s, "ignav_daily_cap", 30)
    clock.freeze(T0)
    yield


@pytest.fixture
async def fs():
    s = FlightSearch(ignav.IgnavAdapter(), serpapi.SerpApiFlightsAdapter(), MemoryCache(), MemoryQuota())
    yield s
    await http.close()


# --- normalisation ---------------------------------------------------------------------------------


def test_ignav_normalize_doc_shape():
    opts = ignav.normalize(fx("ignav_oneway_docshape.json"), query(), Provenance.LIVE, T0)
    assert len(opts) == 2  # empty-segment itinerary skipped
    a, b = opts
    assert a.price.min_minor == 487000 and a.provenance.price.label == Provenance.LIVE
    assert a.attributes.flight_numbers == ["6E6153"] and a.checked_bags
    assert a.provenance.booking.label == Provenance.HANDOFF
    assert a.provenance.availability.label == Provenance.UNAVAILABLE
    # non-INR price is never converted or invented
    assert b.price is None and b.provenance.price.label == Provenance.UNAVAILABLE
    assert b.attributes.stops == 1
    assert b.attributes.airline == "Air India"
    assert b.provenance.schedule.note == "price in USD not shown"
    assert all(not o.is_simulated for o in opts)


def test_serpapi_normalize_doc_shape():
    opts = serpapi.normalize(fx("serpapi_flights_docshape.json"), query(), Provenance.LIVE, T0)
    assert len(opts) == 2
    a, b = opts
    assert a.price.min_minor == 521000 and a.handoff_url.startswith("https://www.google.com/travel")
    assert a.attributes.flight_numbers == ["6E6153"]
    assert b.price is None and b.provenance.price.label == Provenance.UNAVAILABLE
    assert b.overnight  # 23:30 IST red-eye


# --- cache-first and quotas ------------------------------------------------------------------------


@respx.mock
async def test_cache_first_second_call_hits_cache(fs):
    route = respx.post(IGNAV_URL).mock(
        return_value=httpx.Response(200, json=fx("ignav_oneway_docshape.json"))
    )
    r1 = await fs.search(query())
    assert r1.provenance == Provenance.LIVE and len(r1.real_options) == 2
    clock.advance(timedelta(hours=2))
    r2 = await fs.search(query())
    assert route.call_count == 1
    assert r2.provenance == Provenance.CACHED and r2.note is None
    assert all(
        o.provenance.price.label in (Provenance.CACHED, Provenance.UNAVAILABLE) for o in r2.real_options
    )


@respx.mock
async def test_ignav_cap_falls_back_to_serpapi(fs, monkeypatch):
    monkeypatch.setattr(get_settings(), "ignav_daily_cap", 0)
    ig = respx.post(IGNAV_URL).mock(return_value=httpx.Response(200, json={}))
    sp = respx.get(SERP_URL).mock(return_value=httpx.Response(200, json=fx("serpapi_flights_docshape.json")))
    r = await fs.search(query())
    assert ig.call_count == 0 and sp.call_count == 1
    assert r.provenance == Provenance.LIVE
    assert {o.offer_provider_id for o in r.real_options} == {"serpapi_flights"}


@respx.mock
async def test_quota_exhausted_serves_cache_with_note(fs, monkeypatch):
    respx.post(IGNAV_URL).mock(return_value=httpx.Response(200, json=fx("ignav_oneway_docshape.json")))
    await fs.search(query())  # caches DED-BLR
    s = get_settings()
    monkeypatch.setattr(s, "ignav_daily_cap", 0)
    monkeypatch.setattr(s, "serpapi_hourly_cap", 0)
    q = query().model_copy(update={"destination_codes": ("BLR", "MYQ")})  # DED-MYQ not cached
    r = await fs.search(q)
    assert r.provenance == Provenance.CACHED and len(r.real_options) == 2
    assert r.note == "live flight quota reached; showing cached prices"


@respx.mock
async def test_both_exhausted_unavailable(fs, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ignav_daily_cap", 0)
    monkeypatch.setattr(s, "serpapi_hourly_cap", 0)
    ig = respx.post(IGNAV_URL).mock(return_value=httpx.Response(200, json={}))
    sp = respx.get(SERP_URL).mock(return_value=httpx.Response(200, json={}))
    r = await fs.search(query())
    assert ig.call_count == 0 and sp.call_count == 0
    assert r.provenance == Provenance.UNAVAILABLE and r.real_options == []
    assert r.note == "live flight quota reached; no cached prices for this route"


@respx.mock
async def test_timeouts_give_unavailable_with_reason(fs):
    respx.post(IGNAV_URL).mock(side_effect=httpx.ReadTimeout("slow"))
    respx.get(SERP_URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    r = await fs.search(query())
    assert r.provenance == Provenance.UNAVAILABLE and not r.real_options
    assert "Ignav unavailable (ProviderTimeout)" in r.note
    assert "SerpApi unavailable (ProviderTimeout)" in r.note


@respx.mock
async def test_ignav_5xx_falls_through_to_serpapi(fs):
    respx.post(IGNAV_URL).mock(return_value=httpx.Response(503))
    respx.get(SERP_URL).mock(return_value=httpx.Response(200, json=fx("serpapi_flights_docshape.json")))
    r = await fs.search(query())
    assert r.provenance == Provenance.LIVE and r.real_options


@respx.mock
async def test_cache_older_than_seven_days_not_served(fs):
    route = respx.post(IGNAV_URL).mock(
        return_value=httpx.Response(200, json=fx("ignav_oneway_docshape.json"))
    )
    await fs.search(query())
    clock.advance(timedelta(days=7, minutes=1))
    r = await fs.search(query())
    assert route.call_count == 2 and r.provenance == Provenance.LIVE


@respx.mock
async def test_cache_over_72h_still_flagged(fs):
    respx.post(IGNAV_URL).mock(return_value=httpx.Response(200, json=fx("ignav_oneway_docshape.json")))
    await fs.search(query())
    clock.advance(timedelta(hours=80))
    r = await fs.search(query())
    assert r.provenance == Provenance.CACHED and r.note == "cached prices; may have changed"
    assert r.fetched_at == T0


async def test_no_keys_unavailable(fs, monkeypatch):
    monkeypatch.setattr(get_settings(), "ignav_api_key", None)
    monkeypatch.setattr(get_settings(), "serpapi_api_key", None)
    r = await fs.search(query())
    assert r.provenance == Provenance.UNAVAILABLE
    assert r.note == "no live flight source configured and no cached prices"


@respx.mock
async def test_adapter_error_mapping():
    a = ignav.IgnavAdapter()
    respx.post(IGNAV_URL).mock(return_value=httpx.Response(400, text="bad"))
    with pytest.raises(ProviderRejected):
        await a.fetch(query(), "DED", "BLR")
    respx.post(IGNAV_URL).mock(return_value=httpx.Response(502))
    with pytest.raises(ProviderServerError):
        await a.fetch(query(), "DED", "BLR")
    respx.get(SERP_URL).mock(return_value=httpx.Response(200, json={"error": "Invalid API key"}))
    with pytest.raises(ProviderRejected):
        await serpapi.SerpApiFlightsAdapter().fetch(query(), "DED", "BLR")
    await http.close()


# --- booking links --------------------------------------------------------------------------------


@respx.mock
async def test_booking_links_count_quota_and_cache(fs, monkeypatch):
    route = respx.post(LINKS_URL).mock(return_value=httpx.Response(200, json=fx("ignav_links_docshape.json")))
    links = await fs.booking_links("ig-001")
    assert links == [
        {"title": "IndiGo", "url": "https://www.goindigo.in/booking?x=1"},
        {"title": "MakeMyTrip", "url": "https://www.makemytrip.com/f?id=2"},
    ]
    assert sum(v for (scope, _, _), v in fs.quota.counts.items() if scope == "quota:ignav") == 2  # 2 windows
    await fs.booking_links("ig-001")  # within 6 h: cache, no new call or count
    assert route.call_count == 1
    clock.advance(timedelta(hours=7))
    monkeypatch.setattr(get_settings(), "ignav_daily_cap", 0)
    with pytest.raises(QuotaExhausted):
        await fs.booking_links("ig-001")
    assert route.call_count == 1
