"""Shared httpx.AsyncClient with per-provider timeouts (§13.2)."""

from __future__ import annotations

import httpx

# SerpApi Google Flights: 5–14 s measured live for uncached searches (2026-12-17), so 8 s cut real answers off.
TIMEOUTS = {
    "opensky": 6.0,
    "ignav": 8.0,
    "serpapi_flights": 15.0,
    "serpapi_hotels": 15.0,
    "cloudflare": 10.0,
    "default": 8.0,
}
_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(headers={"User-Agent": "MargDarshak/0.1"}, timeout=8.0)
    return _client


def timeout(provider: str) -> float:
    return TIMEOUTS.get(provider, TIMEOUTS["default"])


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
