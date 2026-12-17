"""D-036 Google Hotels via SerpApi: doc-shaped fixture (serpapi.com/google-hotels-api sample fields), respx only."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
import respx

from app import clock
from app.config import get_settings
from app.providers import quota as quota_mod
from app.providers.hotels.serpapi_hotels import SerpApiHotelsAdapter, normalize
from app.providers.stores import MemoryCache, MemoryQuota
from app.services import hotel_service

URL = "https://serpapi.com/search.json"
T0 = datetime(2027, 1, 10, 6, 0, tzinfo=UTC)
CI, CO = date(2027, 1, 20), date(2027, 1, 22)
RAW = {
    "search_metadata": {"google_hotels_url": "https://www.google.com/travel/search?q=hotels+delhi"},
    "ads": [{"name": "Ad Hotel", "extracted_price": 1}],
    "properties": [
        {
            "type": "hotel",
            "name": "Fixture Residency",
            "gps_coordinates": {"latitude": 28.6, "longitude": 77.2},
            "check_in_time": "2:00 PM",
            "check_out_time": "12:00 PM",
            "rate_per_night": {
                "lowest": "₹3,200",
                "extracted_lowest": 3200,
                "extracted_before_taxes_fees": 2800,
            },
            "total_rate": {"lowest": "₹6,400", "extracted_lowest": 6400, "extracted_before_taxes_fees": 5600},
            "prices": [{"source": "Fixture OTA", "rate_per_night": {"extracted_lowest": 3150}}],
            "overall_rating": 4.2,
            "reviews": 812,
            "amenities": ["Free Wi-Fi", "Breakfast"],
            "images": [{"thumbnail": "https://lh.example/thumb.jpg", "original_image": "https://x/o.jpg"}],
        },
        {"type": "hotel"},  # malformed: no name, skipped
        {"name": "No Price Inn", "images": [{"thumbnail": "http://insecure/x.jpg"}]},
    ],
}


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setattr(get_settings(), "serpapi_api_key", "sk-test")
    clock.freeze(T0)
    yield


def reg():
    return SimpleNamespace(
        real={"serpapi_hotels": SerpApiHotelsAdapter()}, cache=MemoryCache(), quota=MemoryQuota()
    )


def test_normalize_keeps_real_fields_skips_bad_rows_and_ads():
    rows = normalize(RAW, "https://fallback")
    assert [r["name"] for r in rows] == ["Fixture Residency", "No Price Inn"]
    a, b = rows
    assert (
        a["per_night_minor"] == 320000
        and a["total_minor"] == 640000
        and a["total_before_taxes_minor"] == 560000
    )
    assert (
        a["rating"] == 4.2
        and a["reviews"] == 812
        and a["sources"] == [{"source": "Fixture OTA", "per_night_minor": 315000}]
    )
    assert a["link"] == "https://www.google.com/travel/search?q=hotels+delhi"
    assert (
        b["per_night_minor"] is None
        and b["total_minor"] is None
        and b["thumbnail"] is None
        and b["rating"] is None
    )


@respx.mock
async def test_offers_live_then_cached_and_one_quota_unit():
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=RAW))
    r = reg()
    first = await hotel_service.offers("city:delhi", "Delhi", CI, CO, 2, registry=r)
    assert first["label"] == "LIVE" and len(first["offers"]) == 2 and first["reason"] is None
    q = route.calls[0].request.url.params
    assert q["engine"] == "google_hotels" and q["currency"] == "INR" and q["check_in_date"] == "2027-01-20"
    assert q["check_out_date"] == "2027-01-22" and q["adults"] == "2"
    clock.freeze(T0 + timedelta(minutes=30))
    again = await hotel_service.offers("city:delhi", "Delhi", CI, CO, 2, registry=r)
    assert again["label"] == "CACHED" and route.call_count == 1


@respx.mock
async def test_provider_failure_is_unavailable_not_an_error():
    respx.get(URL).mock(return_value=httpx.Response(500))
    out = await hotel_service.offers("city:delhi", "Delhi", CI, CO, 1, registry=reg())
    assert out["label"] == "UNAVAILABLE" and out["offers"] == [] and "could not be loaded" in out["reason"]
    assert out["search_url"].startswith("https://www.google.com/travel/search?q=")


async def test_no_key_never_calls_out(monkeypatch):
    monkeypatch.setattr(get_settings(), "serpapi_api_key", None)
    with respx.mock(assert_all_called=False) as m:
        route = m.get(URL)
        out = await hotel_service.offers("city:delhi", "Delhi", CI, CO, 1, registry=reg())
    assert out["label"] == "UNAVAILABLE" and not route.called


async def test_hotels_and_flights_share_one_serpapi_counter(monkeypatch):
    monkeypatch.setattr(get_settings(), "serpapi_hourly_cap", 2)
    q = MemoryQuota()
    assert await quota_mod.consume(q, "serpapi_flights")
    assert await quota_mod.consume(q, "serpapi_hotels")
    assert not await quota_mod.consume(q, "serpapi_hotels")
    assert not await quota_mod.consume(q, "serpapi_flights")
