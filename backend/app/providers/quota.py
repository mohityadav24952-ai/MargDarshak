"""usage_counters checks for external providers (§5.4, §13.1). Counted in the same transaction as the check."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert

from app import clock
from app.config import get_settings
from app.providers.stores import QuotaStore

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _day(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _hour(now: datetime) -> datetime:
    return now.replace(minute=0, second=0, microsecond=0)


def _month(now: datetime) -> datetime:
    return _day(now).replace(day=1)


def ignav_limits(now: datetime | None = None) -> list[tuple[datetime, int]]:
    s, now = get_settings(), (now or clock.now()).astimezone(UTC)
    return [(EPOCH, s.ignav_effective_lifetime_cap), (_day(now), s.ignav_daily_cap)]


def serpapi_limits(now: datetime | None = None) -> list[tuple[datetime, int]]:
    s, now = get_settings(), (now or clock.now()).astimezone(UTC)
    return [(_month(now), s.serpapi_monthly_cap), (_hour(now), s.serpapi_hourly_cap)]


async def consume(store: QuotaStore, provider: str) -> bool:
    limits = {"ignav": ignav_limits, "serpapi_flights": serpapi_limits}[provider]()
    return await store.try_consume(f"quota:{provider}", "global", limits)


class _Exceeded(Exception):
    pass


class DbQuota:
    async def try_consume(self, scope, key, limits) -> bool:
        from app.db import session_scope
        from app.db_models import UsageCounter

        try:
            async with session_scope() as db:
                for ws, lim in limits:
                    stmt = (
                        insert(UsageCounter)
                        .values(scope=scope, key=key, window_start=ws, count=1)
                        .on_conflict_do_update(
                            index_elements=["scope", "key", "window_start"],
                            set_={"count": UsageCounter.count + 1},
                        )
                        .returning(UsageCounter.count)
                    )
                    if (await db.execute(stmt)).scalar_one() > lim:
                        raise _Exceeded()
        except _Exceeded:
            return False
        return True
