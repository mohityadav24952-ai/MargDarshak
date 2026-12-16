"""OpenSky Network flight positions (D-027): GET https://opensky-network.org/api/states/all with a bounding box.

Anonymous access works without credentials (400 credits a day, 10 s resolution, latest state vectors only).
With OPENSKY_CLIENT_ID / OPENSKY_CLIENT_SECRET (an API client created on the OpenSky account page) the
OAuth2 client-credentials token raises the allowance to 4,000 credits a day. A bounding box of ≤ 25 sq° costs
1 credit, 25–100 sq° 2, 100–400 sq° 3, larger 4. Calls are counted against OPENSKY_DAILY_CAP (usage_counters).

Only the route's bounding box is sent: no traveller or session data ever reaches OpenSky.

Matching is strict: the flight number's airline must have a verified ICAO callsign prefix below, the callsign
must match exactly, exactly one aircraft may carry it, and its last contact must be recent. Anything else is
reported as not matched; a position is never guessed or interpolated.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from app.config import get_settings
from app.providers import http

BASE = "https://opensky-network.org/api"
TOKEN_URL = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
ATTRIBUTION = "The OpenSky Network, https://opensky-network.org"

# IATA airline designator → ICAO callsign prefix. Only carriers whose ATC callsign is the ICAO code followed by the
# flight number. Anything not listed is reported as "cannot be matched", never guessed.
ICAO_PREFIX: dict[str, str] = {
    "AI": "AIC",  # Air India
    "6E": "IGO",  # IndiGo
    "IX": "AXB",  # Air India Express
    "SG": "SEJ",  # SpiceJet
    "QP": "AKJ",  # Akasa Air
    "9I": "LLR",  # Alliance Air
    "UK": "VTI",  # Vistara (historic flights)
    "EK": "UAE",  # Emirates
    "QR": "QTR",  # Qatar Airways
    "EY": "ETD",  # Etihad
    "SQ": "SIA",  # Singapore Airlines
    "BA": "BAW",  # British Airways
    "LH": "DLH",  # Lufthansa
}

STALE_AFTER_S = 120  # a state whose last contact is older than this is not shown as LIVE


@dataclass(frozen=True)
class Box:
    lamin: float
    lomin: float
    lamax: float
    lomax: float

    @property
    def area(self) -> float:
        return (self.lamax - self.lamin) * (self.lomax - self.lomin)


@dataclass(frozen=True)
class AircraftState:
    icao24: str
    callsign: str
    lat: float
    lon: float
    baro_altitude_m: float | None
    geo_altitude_m: float | None
    on_ground: bool
    velocity_ms: float | None
    true_track_deg: float | None
    last_contact: datetime


def callsign_for(flight_number: str) -> str | None:
    """'6E2131' → 'IGO2131'; None when the airline is not in the verified table or the number is unusual."""
    m = re.fullmatch(r"([A-Z0-9]{2})\s*0*(\d{1,4}[A-Z]?)", flight_number.strip().upper())
    if not m:
        return None
    prefix = ICAO_PREFIX.get(m.group(1))
    return f"{prefix}{m.group(2)}" if prefix else None


def route_box(a: tuple[float, float], b: tuple[float, float], pad_deg: float = 1.0) -> Box:
    """Bounding box around two airports (lat, lon), padded so an aircraft on approach or departure is inside."""
    return Box(
        lamin=round(min(a[0], b[0]) - pad_deg, 3),
        lomin=round(min(a[1], b[1]) - pad_deg, 3),
        lamax=round(max(a[0], b[0]) + pad_deg, 3),
        lomax=round(max(a[1], b[1]) + pad_deg, 3),
    )


def parse_states(raw: dict[str, Any]) -> list[AircraftState]:
    """State vector order (REST docs): 0 icao24, 1 callsign, 4 last_contact, 5 lon, 6 lat, 7 baro_altitude,
    8 on_ground, 9 velocity, 10 true_track, 13 geo_altitude. Rows without a position are dropped."""
    out = []
    for s in raw.get("states") or []:
        if not isinstance(s, list) or len(s) < 14 or s[5] is None or s[6] is None or s[4] is None:
            continue
        out.append(
            AircraftState(
                icao24=str(s[0]),
                callsign=str(s[1] or "").strip().upper(),
                lat=float(s[6]),
                lon=float(s[5]),
                baro_altitude_m=float(s[7]) if s[7] is not None else None,
                geo_altitude_m=float(s[13]) if s[13] is not None else None,
                on_ground=bool(s[8]),
                velocity_ms=float(s[9]) if s[9] is not None else None,
                true_track_deg=float(s[10]) if s[10] is not None else None,
                last_contact=datetime.fromtimestamp(int(s[4]), tz=UTC),
            )
        )
    return out


def match(states: list[AircraftState], callsign: str, now: datetime) -> tuple[AircraftState | None, str]:
    """Returns (state, reason). A state only when exactly one aircraft carries the callsign and it is fresh."""
    hits = [s for s in states if s.callsign == callsign]
    if not hits:
        return None, "no aircraft with this callsign is reporting on the route right now"
    if len(hits) > 1:
        return None, "more than one aircraft reports this callsign, so it cannot be matched reliably"
    s = hits[0]
    if (now - s.last_contact).total_seconds() > STALE_AFTER_S:
        return None, "the last report from this aircraft is too old to show as live"
    return s, "matched by exact callsign"


class OpenSkyError(Exception):
    """Unreachable, rejected or rate limited; `retry_after_s` is set for 429."""

    def __init__(self, message: str, retry_after_s: int | None = None):
        super().__init__(message)
        self.retry_after_s = retry_after_s


class OpenSkyClient:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client
        self._token: tuple[str, float] | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        return self._client or http.client()

    async def _auth_header(self) -> dict[str, str]:
        s = get_settings()
        if not (s.opensky_client_id and s.opensky_client_secret):
            return {}  # anonymous access
        if self._token and self._token[1] > time.monotonic():
            return {"Authorization": f"Bearer {self._token[0]}"}
        r = await self.client.post(
            TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": s.opensky_client_id,
                "client_secret": s.opensky_client_secret,
            },
            timeout=http.timeout("opensky"),
        )
        if r.status_code != 200:
            raise OpenSkyError(f"token request failed with HTTP {r.status_code}")
        body = r.json()
        ttl = int(body.get("expires_in") or 1800)
        self._token = (body["access_token"], time.monotonic() + max(ttl - 60, 60))
        return {"Authorization": f"Bearer {self._token[0]}"}

    async def states(self, box: Box) -> list[AircraftState]:
        params = {"lamin": box.lamin, "lomin": box.lomin, "lamax": box.lamax, "lomax": box.lomax}
        try:
            headers = await self._auth_header()
            r = await self.client.get(
                f"{BASE}/states/all", params=params, headers=headers, timeout=http.timeout("opensky")
            )
            if r.status_code == 401 and headers:
                self._token = None  # expired token: one refresh, then give up
                r = await self.client.get(
                    f"{BASE}/states/all",
                    params=params,
                    headers=await self._auth_header(),
                    timeout=http.timeout("opensky"),
                )
        except httpx.TimeoutException as e:
            raise OpenSkyError("OpenSky did not answer in time") from e
        except httpx.HTTPError as e:
            raise OpenSkyError(f"OpenSky unreachable ({type(e).__name__})") from e
        if r.status_code == 429:
            retry = r.headers.get("X-Rate-Limit-Retry-After-Seconds")
            raise OpenSkyError(
                "OpenSky rate limit reached", int(retry) if retry and retry.isdigit() else None
            )
        if r.status_code != 200:
            raise OpenSkyError(f"OpenSky answered HTTP {r.status_code}")
        return parse_states(r.json())
