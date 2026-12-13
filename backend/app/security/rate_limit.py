"""Rate limits: usage_counters (fixed windows) and an in-memory per-IP token bucket (§9.2, §13.1)."""

from __future__ import annotations

import hashlib
import math
import time
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.config import get_settings
from app.errors import RateLimited
from app.repositories import ops as ops_repo


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def ip_hash(ip: str) -> bytes:
    return hashlib.sha256((get_settings().ip_hash_salt + ip).encode()).digest()


def ip_key(request: Request) -> str:
    return ip_hash(client_ip(request)).hex()[:32]


class TokenBucket:
    """In-memory; losing it on restart is harmless. Never touches the DB (polling-safe)."""

    def __init__(self, rate_per_minute: int, burst: int | None = None):
        self.rate = rate_per_minute / 60.0
        self.capacity = float(burst or rate_per_minute)
        self._state: dict[str, tuple[float, float]] = {}

    def take(self, key: str, now: float | None = None) -> float:
        """Returns 0 if allowed, else seconds to wait."""
        now = time.monotonic() if now is None else now
        tokens, last = self._state.get(key, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        if tokens >= 1:
            self._state[key] = (tokens - 1, now)
            if len(self._state) > 50_000:
                self._state.clear()
            return 0.0
        self._state[key] = (tokens, now)
        return (1 - tokens) / self.rate


_buckets: dict[str, TokenBucket] = {}


def bucket(scope: str, per_minute: int) -> TokenBucket:
    b = _buckets.get(scope)
    if b is None or b.capacity != per_minute:
        b = _buckets[scope] = TokenBucket(per_minute)
    return b


def reset_buckets() -> None:
    _buckets.clear()


def check_bucket(scope: str, key: str, per_minute: int) -> None:
    wait = bucket(scope, per_minute).take(key)
    if wait > 0:
        raise RateLimited(headers={"Retry-After": str(math.ceil(wait))}, details={"scope": scope})


def window_start(window_seconds: int, at: datetime | None = None) -> datetime:
    at = at or clock.now()
    epoch = int(at.timestamp())
    return datetime.fromtimestamp(epoch - epoch % window_seconds, tz=UTC)


async def check_counter(db: AsyncSession, scope: str, key: str, limit: int, window_seconds: int) -> None:
    """usage_counters upsert; raises 429 with Retry-After when over the limit."""
    ws = window_start(window_seconds)
    count = await ops_repo.increment_counter(db, scope, key, ws)
    if count > limit:
        retry = int((ws.timestamp() + window_seconds) - clock.now().timestamp()) + 1
        raise RateLimited(headers={"Retry-After": str(max(retry, 1))}, details={"scope": scope})
