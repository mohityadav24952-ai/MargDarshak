"""Shared API dependencies: db, session, rate limits, demo_only, idempotent wrapper."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.db_models import AppSession
from app.errors import DemoOnly
from app.security.idempotency import run_idempotent
from app.security.rate_limit import check_bucket, check_counter, ip_key
from app.security.sessions import require_session

__all__ = [
    "get_db",
    "require_session",
    "demo_only",
    "rate_limit",
    "ip_rate_limit",
    "session_rate_limit",
    "WRITE",
    "PROVIDER",
    "BOOKING",
    "Idem",
]


async def demo_only(session: AppSession = Depends(require_session)) -> AppSession:
    if not session.demo_mode:
        raise DemoOnly()
    return session


def ip_rate_limit(scope: str, per_minute_attr: str):
    async def dep(request: Request) -> None:
        check_bucket(scope, ip_key(request), getattr(get_settings(), per_minute_attr))

    return dep


def session_rate_limit(scope: str, per_minute_attr: str):
    """In-memory per-session token bucket: no DB query, so it is safe on every write and provider call."""

    async def dep(session: AppSession = Depends(require_session)) -> None:
        check_bucket(f"session:{scope}", str(session.id), getattr(get_settings(), per_minute_attr))

    return dep


def rate_limit(scope: str, limit_attr: str, window_seconds: int, per: str = "session"):
    """usage_counters-backed limit (not used for GET polling of own resources)."""

    async def dep(
        request: Request, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
    ) -> None:
        key = str(session.id) if per == "session" else ip_key(request)
        await check_counter(db, f"rl:{per}:{scope}", key, getattr(get_settings(), limit_attr), window_seconds)

    return dep


WRITE = session_rate_limit("write", "rl_write_per_minute")
PROVIDER = session_rate_limit("provider", "rl_provider_per_minute")
BOOKING = rate_limit("booking", "rl_booking_per_hour", 3600)


class Idem:
    """Idempotency helper bound to a request: `return await idem(lambda: work(), 202)`."""

    def __init__(
        self,
        request: Request,
        db: AsyncSession = Depends(get_db),
        session: AppSession = Depends(require_session),
    ):
        self.request, self.db, self.session = request, db, session

    async def __call__(self, handler: Callable[[], Awaitable[Any]], status_code: int = 200) -> JSONResponse:
        return await run_idempotent(self.request, self.db, self.session, handler, status_code)
