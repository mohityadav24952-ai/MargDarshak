"""SerpApi Google Flights (engine=google_flights, one-way type=2, currency INR). Used to warm demo corridors
and as a gap-filler. Handoff is the pre-filled Google Flights URL from search_metadata (not billable)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.config import get_settings
from app.domain.enums import Mode, Provenance
from app.domain.models import LegOption, LegQuery
from app.domain.money import rupees
from app.providers import http
from app.providers.base import (
    Capability,
    ProviderAdapter,
    ProviderRateLimited,
    ProviderRejected,
    ProviderServerError,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.providers.flights.common import flight_option

URL = "https://serpapi.com/search.json"
IST = ZoneInfo("Asia/Kolkata")


def _local(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=IST)  # domestic India: IST


def normalize(raw: dict[str, Any], q: LegQuery, label: Provenance, fetched_at: datetime) -> list[LegOption]:
    out = []
    handoff = (raw.get("search_metadata") or {}).get("google_flights_url")
    for group in ("best_flights", "other_flights"):
        for it in raw.get(group) or []:
            fl = it.get("flights") or []
            if not fl:
                continue
            nums = [f.get("flight_number", "").replace(" ", "") for f in fl]
            price = it.get("price")
            out.append(
                flight_option(
                    provider="serpapi_flights",
                    q=q,
                    from_code=fl[0]["departure_airport"]["id"],
                    to_code=fl[-1]["arrival_airport"]["id"],
                    dep=_local(fl[0]["departure_airport"]["time"]),
                    arr=_local(fl[-1]["arrival_airport"]["time"]),
                    duration=int(it.get("total_duration") or 0),
                    airline=fl[0].get("airline", ""),
                    flight_numbers=nums,
                    price_minor=rupees(price) if isinstance(price, int | float) else None,
                    label=label,
                    fetched_at=fetched_at,
                    handoff_url=handoff,
                    fare_family=fl[0].get("travel_class"),
                )
            )
    return out


class SerpApiFlightsAdapter(ProviderAdapter):
    id = "serpapi_flights"
    mode = Mode.FLIGHT
    display_name = "Google Flights via SerpApi"
    capabilities = Capability.SEARCH | Capability.HANDOFF
    default_provenance = Provenance.LIVE

    def configured(self) -> bool:
        return bool(get_settings().serpapi_api_key)

    async def fetch(self, q: LegQuery, origin: str, dest: str) -> dict:
        params = {
            "engine": "google_flights",
            "departure_id": origin,
            "arrival_id": dest,
            "outbound_date": q.date.isoformat(),
            "type": "2",
            "currency": "INR",
            "hl": "en",
            "gl": "in",
            "adults": str(q.passengers),
            "api_key": get_settings().serpapi_api_key or "",
        }
        try:
            r = await http.client().get(URL, params=params, timeout=http.timeout(self.id))
        except httpx.TimeoutException as e:
            raise ProviderTimeout(str(e)) from e
        except httpx.TransportError as e:
            raise ProviderUnavailable(str(e)) from e
        if r.status_code == 429:
            raise ProviderRateLimited("serpapi 429")
        if r.status_code >= 500:
            raise ProviderServerError(f"serpapi {r.status_code}")
        if r.status_code >= 400:
            raise ProviderRejected(f"serpapi {r.status_code}")
        data = r.json()
        if data.get("error") and "no results" not in str(data["error"]).lower():
            raise ProviderRejected(str(data["error"])[:200])
        return data
