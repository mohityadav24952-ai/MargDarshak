"""Ignav flights (https://ignav.com/docs): POST /api/fares/one-way, header X-Api-Key, market IN.

Free allowance is 1,000 requests once (not monthly): hard caps 900 lifetime / 30 per day (config).
No QUOTE capability: prices are never re-quoted through Ignav. Booking links are a separate billable call
(POST /api/fares/booking-links) made only when the user clicks "Book on site" (counted, cached 6 h).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
import structlog

from app.config import get_settings
from app.domain.enums import Mode, Provenance
from app.domain.models import LegOption, LegQuery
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

log = structlog.get_logger()
BASE = "https://ignav.com/api"


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _rows(raw: dict[str, Any], q: LegQuery, label: Provenance, fetched_at: datetime) -> list[LegOption]:
    out = []
    for it in raw.get("itineraries", []):
        ob = it.get("outbound") or {}
        segs = ob.get("segments") or []
        if not segs:
            continue
        price = it.get("price") or {}
        price_minor = (
            int(round(float(price["amount"]) * 100))
            if price.get("currency") == "INR" and price.get("amount") is not None
            else None
        )
        nums = [f"{s.get('marketing_carrier_code', '')}{s.get('flight_number', '')}" for s in segs]
        airline = (
            ob.get("carrier")
            or segs[0].get("operating_carrier_name")
            or segs[0].get("marketing_carrier_code", "")
        )
        bags = it.get("bags") or {}
        out.append(
            flight_option(
                provider="ignav",
                q=q,
                from_code=segs[0]["departure_airport"],
                to_code=segs[-1]["arrival_airport"],
                dep=_dt(segs[0]["departure_time_utc"]),
                arr=_dt(segs[-1]["arrival_time_utc"]),
                duration=int(ob.get("duration_minutes") or 0),
                airline=airline,
                flight_numbers=nums,
                price_minor=price_minor,
                label=label,
                fetched_at=fetched_at,
                handoff_url=None,
                extra_ref=it.get("ignav_id", ""),
                offer_id=it.get("ignav_id"),
                checked_bags=bags.get("checked"),
                note=None
                if price_minor is not None or not price
                else f"price in {price.get('currency')} not shown",
            )
        )
    return out


def normalize(raw: dict[str, Any], q: LegQuery, label: Provenance, fetched_at: datetime) -> list[LegOption]:
    """Row by row: one malformed itinerary is skipped (and logged), never drops the rest (D-030)."""
    items = raw.get("itineraries") if isinstance(raw, dict) else None
    out: list[LegOption] = []
    skipped = 0
    for it in items if isinstance(items, list) else []:
        try:
            out += _rows({"itineraries": [it]}, q, label, fetched_at)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            skipped += 1
    if skipped:
        log.warning("ignav_rows_skipped", skipped=skipped)
    return out


class IgnavAdapter(ProviderAdapter):
    id = "ignav"
    mode = Mode.FLIGHT
    display_name = "Ignav"
    capabilities = Capability.SEARCH | Capability.HANDOFF
    default_provenance = Provenance.LIVE

    def configured(self) -> bool:
        return bool(get_settings().ignav_api_key)

    async def _post(self, path: str, body: dict) -> dict:
        try:
            r = await http.client().post(
                f"{BASE}{path}",
                json=body,
                timeout=http.timeout(self.id),
                headers={"X-Api-Key": get_settings().ignav_api_key or ""},
            )
        except httpx.TimeoutException as e:
            raise ProviderTimeout(str(e)) from e
        except httpx.TransportError as e:
            raise ProviderUnavailable(str(e)) from e
        if r.status_code == 429:
            raise ProviderRateLimited("ignav 429")
        if r.status_code >= 500:
            raise ProviderServerError(f"ignav {r.status_code}")
        if r.status_code >= 400:
            raise ProviderRejected(f"ignav {r.status_code}: {r.text[:200]}")
        try:
            data = r.json()
        except ValueError as e:
            raise ProviderServerError("ignav returned a body that is not JSON") from e
        if not isinstance(data, dict):
            raise ProviderServerError("ignav returned an unexpected JSON shape")
        return data

    async def fetch(self, q: LegQuery, origin: str, dest: str) -> dict:
        return await self._post(
            "/fares/one-way",
            {
                "origin": origin,
                "destination": dest,
                "departure_date": q.date.isoformat(),
                "adults": q.passengers,
                "market": "IN",
            },
        )

    async def booking_links(self, ignav_id: str) -> list[dict]:
        raw = await self._post("/fares/booking-links", {"ignav_id": ignav_id})
        links = []
        for opt in raw.get("booking_options", []):
            for link in opt.get("links", []):
                if link.get("url"):
                    url = link["url"] if link["url"].startswith("http") else f"https://{link['url']}"
                    links.append({"title": link.get("provider_name") or "Book on site", "url": url})
        return links
