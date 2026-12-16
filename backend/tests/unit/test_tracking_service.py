"""D-027 flight position service: window, quota, matching and honest unavailability; OpenSky is faked."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.providers.flights.opensky import AircraftState, OpenSkyError
from app.providers.stores import MemoryQuota
from app.services import tracking_service as ts

NOW = datetime(2026, 12, 23, 5, 0, tzinfo=UTC)
LEG_ID = uuid.uuid4()


def leg(
    mode="FLIGHT",
    numbers=("6E2131",),
    dep=NOW - timedelta(minutes=30),
    arr=NOW + timedelta(minutes=40),
    sim=False,
):
    return SimpleNamespace(
        id=LEG_ID,
        mode=mode,
        offer_snapshot={"attributes": {"flight_numbers": list(numbers)}, "is_simulated": sim},
        depart_at=dep,
        arrive_at=arr,
        from_location_id="apt:JAI",
        to_location_id="apt:DEL",
    )


class FakeClient:
    def __init__(self, states=None, error=None):
        self.states_list, self.error, self.calls = states or [], error, 0

    async def states(self, box):
        self.calls += 1
        if self.error:
            raise self.error
        return self.states_list


def aircraft(callsign="IGO2131", contact=NOW - timedelta(seconds=20)):
    return AircraftState("800c1a", callsign, 27.4, 76.9, 10600.0, 10900.0, False, 231.5, 32.0, contact)


@pytest.fixture(autouse=True)
def _repos(monkeypatch):
    ts.reset_cache()
    monkeypatch.setattr(get_settings(), "opensky_enabled", True)
    monkeypatch.setattr(get_settings(), "opensky_daily_cap", 150)
    state = {"leg": leg()}

    async def fake_leg(db, leg_id, journey_id=None):
        return state["leg"] if leg_id == LEG_ID else None

    async def fake_places(db, ids):
        return {
            "apt:JAI": SimpleNamespace(lat=26.82, lon=75.81),
            "apt:DEL": SimpleNamespace(lat=28.57, lon=77.10),
        }

    monkeypatch.setattr(ts.jrepo, "leg", fake_leg)
    monkeypatch.setattr(ts.locrepo, "get_many", fake_places)
    return state


J = SimpleNamespace(id=uuid.uuid4())


async def call(client, quota=None):
    return await ts.flight_position(
        None, J, LEG_ID, client=client, quota_store=quota or MemoryQuota(), now=NOW
    )


async def test_live_position_with_provenance_and_last_contact():
    c = FakeClient([aircraft(), aircraft("AIC17")])
    r = await call(c)
    assert r["status"] == "live" and r["callsign"] == "IGO2131"
    assert r["position"]["lat"] == 27.4 and r["position"]["ground_speed_kmh"] == 833
    assert r["provenance"]["label"] == "LIVE" and r["provenance"]["source"] == "opensky"
    assert r["last_contact"] == NOW - timedelta(seconds=20)


async def test_no_match_is_reported_without_a_position():
    r = await call(FakeClient([aircraft("IGO9999")]))
    assert r["status"] == "not_matched" and r["position"] is None
    assert r["provenance"]["label"] == "UNAVAILABLE"


async def test_outside_window_does_not_call_the_provider(_repos):
    _repos["leg"] = leg(dep=NOW + timedelta(hours=3), arr=NOW + timedelta(hours=5))
    c = FakeClient([aircraft()])
    r = await call(c)
    assert r["status"] == "outside_window" and c.calls == 0


@pytest.mark.parametrize(
    ("kw", "status"),
    [
        ({"mode": "TRAIN"}, "unsupported"),
        ({"sim": True}, "unsupported"),
        ({"numbers": ("6E2131", "6E512")}, "unsupported"),
        ({"numbers": ("ZZ123",)}, "not_matched"),
    ],
)
async def test_legs_that_cannot_be_tracked_say_why(_repos, kw, status):
    _repos["leg"] = leg(**kw)
    c = FakeClient([aircraft()])
    r = await call(c)
    assert r["status"] == status and r["position"] is None and c.calls == 0


async def test_daily_cap_stops_calls(monkeypatch):
    monkeypatch.setattr(get_settings(), "opensky_daily_cap", 0)
    c = FakeClient([aircraft()])
    r = await call(c)
    assert r["status"] == "unavailable" and "allowance" in r["note"] and c.calls == 0


async def test_provider_error_is_unavailable_with_retry_hint():
    r = await call(FakeClient(error=OpenSkyError("OpenSky rate limit reached", 900)))
    assert r["status"] == "unavailable" and "15 min" in r["note"]


async def test_repeat_calls_within_cache_window_reuse_one_provider_call():
    c, q = FakeClient([aircraft()]), MemoryQuota()
    await call(c, q)
    await call(c, q)
    assert c.calls == 1


async def test_disabled_server_never_calls(monkeypatch):
    monkeypatch.setattr(get_settings(), "opensky_enabled", False)
    c = FakeClient([aircraft()])
    r = await call(c)
    assert r["status"] == "unavailable" and c.calls == 0
