"""Cache / quota / timetable / ledger stores used by adapters: DB-backed in the app, in-memory in unit tests."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol


class CacheStore(Protocol):
    async def get(self, key: str) -> tuple[dict[str, Any], datetime] | None: ...
    async def put(
        self,
        key: str,
        provider_id: str,
        query: dict,
        response: dict,
        fetched_at: datetime,
        expires_at: datetime,
    ) -> None: ...


class QuotaStore(Protocol):
    async def try_consume(self, scope: str, key: str, limits: list[tuple[datetime, int]]) -> bool:
        """Atomically add 1 to each (window_start, limit) counter unless any would exceed its limit."""
        ...


class MemoryCache:
    def __init__(self):
        self.data: dict[str, tuple[dict, datetime, datetime]] = {}

    async def get(self, key):
        v = self.data.get(key)
        return (v[0], v[1]) if v else None

    async def put(self, key, provider_id, query, response, fetched_at, expires_at):
        self.data[key] = (response, fetched_at, expires_at)


class MemoryQuota:
    def __init__(self):
        self.counts: dict[tuple[str, str, datetime], int] = {}

    async def try_consume(self, scope, key, limits):
        for ws, lim in limits:
            if self.counts.get((scope, key, ws), 0) + 1 > lim:
                return False
        for ws, _ in limits:
            self.counts[(scope, key, ws)] = self.counts.get((scope, key, ws), 0) + 1
        return True
