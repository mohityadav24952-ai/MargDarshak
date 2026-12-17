"""D-027 OpenSky flight positions: doc-shaped fixture (REST docs field order), respx; never the live API."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import respx

from app.config import get_settings
from app.providers.flights import opensky
from app.providers.flights.opensky import Box, OpenSkyClient, OpenSkyError, callsign_for, match, parse_states

FIX = Path(__file__).resolve().parents[2] / "fixtures"
STATES_URL = "https://opensky-network.org/api/states/all"
NOW = datetime.fromtimestamp(1798091400, tz=UTC)
BOX = Box(lamin=25.9, lomin=74.8, lamax=29.6, lomax=78.2)


def states_json() -> dict:
    return json.loads((FIX / "opensky_states_docshape.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _anonymous(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "opensky_client_id", None)
    monkeypatch.setattr(s, "opensky_client_secret", None)


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("6E2131", "IGO2131"),
        ("AI 017", "AIC17"),
        ("IX0455", "AXB455"),
        ("QP1402", "AKJ1402"),
        ("ZZ123", None),
        ("6E", None),
    ],
)
def test_callsign_uses_only_the_verified_prefix_table(number, expected):
    assert callsign_for(number) == expected


def test_parse_drops_rows_without_a_position_and_reads_fields_by_doc_order():
    rows = parse_states(states_json())
    assert [r.callsign for r in rows] == ["IGO2131", "AIC1717", "AXB0455"]
    igo = rows[0]
    assert (igo.lat, igo.lon, igo.on_ground) == (27.405, 76.912, False)
    assert igo.velocity_ms == 231.5 and igo.true_track_deg == 32.4 and igo.geo_altitude_m == 10980.0


def test_match_requires_exact_callsign_and_fresh_contact():
    rows = parse_states(states_json())
    s, why = match(rows, "IGO2131", NOW)
    assert s is not None and why == "matched by exact callsign"
    assert match(rows, "IGO213", NOW)[0] is None  # prefix of a callsign is not a match
    stale, why = match(rows, "AXB0455", NOW)  # last contact 1400 s ago
    assert stale is None and "too old" in why


def test_two_aircraft_with_one_callsign_are_not_matched():
    rows = parse_states(states_json())
    s, why = match([rows[0], rows[0]], "IGO2131", NOW)
    assert s is None and "more than one" in why


def test_route_box_pads_both_airports():
    box = opensky.route_box((26.82, 75.81), (28.57, 77.10))
    assert box == Box(25.82, 74.81, 29.57, 78.1)
    assert box.area < 25  # a 1-credit query


@respx.mock
async def test_states_sends_only_the_box_anonymously():
    route = respx.get(STATES_URL).mock(return_value=httpx.Response(200, json=states_json()))
    rows = await OpenSkyClient(httpx.AsyncClient()).states(BOX)
    assert len(rows) == 3
    req = route.calls.last.request
    assert dict(req.url.params) == {"lamin": "25.9", "lomin": "74.8", "lamax": "29.6", "lomax": "78.2"}
    assert "authorization" not in req.headers


@respx.mock
async def test_rate_limit_carries_retry_after():
    respx.get(STATES_URL).mock(
        return_value=httpx.Response(429, headers={"X-Rate-Limit-Retry-After-Seconds": "900"})
    )
    with pytest.raises(OpenSkyError) as e:
        await OpenSkyClient(httpx.AsyncClient()).states(BOX)
    assert e.value.retry_after_s == 900


@respx.mock
async def test_client_credentials_token_is_used_and_reused(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "opensky_client_id", "cid")
    monkeypatch.setattr(s, "opensky_client_secret", "secret")
    tok = respx.post(opensky.TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "t1", "expires_in": 1800})
    )
    st = respx.get(STATES_URL).mock(return_value=httpx.Response(200, json=states_json()))
    c = OpenSkyClient(httpx.AsyncClient())
    await c.states(BOX)
    await c.states(BOX)
    assert tok.call_count == 1
    assert st.calls.last.request.headers["authorization"] == "Bearer t1"


@respx.mock
async def test_server_error_is_reported_not_guessed():
    respx.get(STATES_URL).mock(return_value=httpx.Response(503))
    with pytest.raises(OpenSkyError, match="HTTP 503"):
        await OpenSkyClient(httpx.AsyncClient()).states(BOX)


def test_parse_survives_missing_and_malformed_states():
    from app.providers.flights.opensky import parse_states

    assert parse_states({}) == [] and parse_states({"states": None}) == []
    rows = parse_states({"states": [None, "x", [1, 2], ["abc", "IGO123 ", None, None, "t", "lon", "lat"]]})
    assert rows == []
