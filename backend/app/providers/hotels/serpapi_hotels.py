"""Google Hotels via SerpApi (D-036): live nightly and total prices for a city and dates, INR. Read only: no
booking. Shares the SerpApi account quota with flights. Every offer links to Google's own hotel page or search,
where the traveller picks a booking site."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from urllib.parse import quote_plus

import httpx
import structlog

from app.config import get_settings
from app.domain.enums import Mode, Provenance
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

log = structlog.get_logger()
URL = "https://serpapi.com/search.json"
MAX_OFFERS = 12


def google_hotels_url(city_name: str, check_in: date, check_out: date) -> str:
    return "https://www.google.com/travel/search?q=" + quote_plus(
        f"hotels in {city_name} {check_in.isoformat()} to {check_out.isoformat()}"
    )


def _minor(block: Any, key: str = "extracted_lowest") -> int | None:
    v = block.get(key) if isinstance(block, dict) else None
    return rupees(v) if isinstance(v, int | float) and v > 0 else None


def _offer(p: dict[str, Any], fallback_url: str) -> dict[str, Any] | None:
    name = p.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    imgs = p.get("images") if isinstance(p.get("images"), list) else []
    thumb = next((i.get("thumbnail") for i in imgs if isinstance(i, dict) and i.get("thumbnail")), None)
    gps = p.get("gps_coordinates") if isinstance(p.get("gps_coordinates"), dict) else {}
    sources = []
    for s in (p.get("prices") or [])[:4] if isinstance(p.get("prices"), list) else []:
        if isinstance(s, dict) and s.get("source"):
            sources.append(
                {"source": str(s["source"])[:60], "per_night_minor": _minor(s.get("rate_per_night"))}
            )
    rating = p.get("overall_rating")
    return {
        "name": name.strip()[:120],
        "type": str(p.get("type") or "hotel")[:40],
        "per_night_minor": _minor(p.get("rate_per_night")),
        "total_minor": _minor(p.get("total_rate")),
        "total_before_taxes_minor": _minor(p.get("total_rate"), "extracted_before_taxes_fees"),
        "rating": float(rating) if isinstance(rating, int | float) else None,
        "reviews": int(p["reviews"]) if isinstance(p.get("reviews"), int) else None,
        "hotel_class": p.get("extracted_hotel_class")
        if isinstance(p.get("extracted_hotel_class"), int)
        else None,
        "amenities": [str(a)[:40] for a in (p.get("amenities") or [])[:6] if isinstance(a, str)],
        "check_in_time": p.get("check_in_time") if isinstance(p.get("check_in_time"), str) else None,
        "check_out_time": p.get("check_out_time") if isinstance(p.get("check_out_time"), str) else None,
        "thumbnail": thumb if isinstance(thumb, str) and thumb.startswith("https://") else None,
        "lat": gps.get("latitude"),
        "lon": gps.get("longitude"),
        "sources": sources,
        "link": p["link"]
        if isinstance(p.get("link"), str) and p["link"].startswith("https://")
        else fallback_url,
    }


def normalize(raw: dict[str, Any], fallback_url: str) -> list[dict[str, Any]]:
    """Row by row: a malformed property is skipped (and counted), never drops the rest. Ads are left out."""
    if not isinstance(raw, dict) or not isinstance(raw.get("properties"), list):
        return []
    meta = raw.get("search_metadata") if isinstance(raw.get("search_metadata"), dict) else {}
    url = meta.get("google_hotels_url") if isinstance(meta.get("google_hotels_url"), str) else fallback_url
    out, skipped = [], 0
    for p in raw["properties"]:
        try:
            o = _offer(p, url) if isinstance(p, dict) else None
        except (KeyError, TypeError, ValueError, AttributeError):
            o = None
        if o is None:
            skipped += 1
            continue
        out.append(o)
        if len(out) >= MAX_OFFERS:
            break
    if skipped:
        log.warning("serpapi_hotels_rows_skipped", skipped=skipped)
    return out


class SerpApiHotelsAdapter(ProviderAdapter):
    id = "serpapi_hotels"
    mode = Mode.HOTEL
    display_name = "Google Hotels via SerpApi"
    capabilities = Capability.SEARCH | Capability.HANDOFF
    default_provenance = Provenance.LIVE

    def configured(self) -> bool:
        return bool(get_settings().serpapi_api_key)

    async def search(self, q):  # hotel offers go through hotel_service.offers, not the route engine
        from app.providers.base import CapabilityNotSupported

        raise CapabilityNotSupported("Use hotel_service.offers for hotel prices.")

    async def fetch(self, city_name: str, check_in: date, check_out: date, adults: int) -> dict:
        params = {
            "engine": "google_hotels",
            "q": f"hotels in {city_name}, India",
            "check_in_date": check_in.isoformat(),
            "check_out_date": check_out.isoformat(),
            "adults": str(adults),
            "currency": "INR",
            "hl": "en",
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
        try:
            data = r.json()
        except ValueError as e:
            raise ProviderServerError("serpapi returned a body that is not JSON") from e
        if not isinstance(data, dict):
            raise ProviderServerError("serpapi returned an unexpected JSON shape")
        err = str(data.get("error") or "")
        if err and "hasn't returned any results" not in err.lower() and "no results" not in err.lower():
            raise ProviderRejected(err[:200])
        return data


def fetched_label(fetched_at: datetime, now: datetime) -> str:
    return str(Provenance.LIVE) if (now - fetched_at).total_seconds() < 120 else str(Provenance.CACHED)
