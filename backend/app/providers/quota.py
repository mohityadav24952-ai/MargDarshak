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


def opensky_limits(now: datetime | None = None) -> list[tuple[datetime, int]]:
    s, now = get_settings(), (now or clock.now()).astimezone(UTC)
    return [(_day(now), s.opensky_daily_cap)]


async def consume(store: QuotaStore, provider: str) -> bool:
    # One SerpApi account serves flights and hotels (D-036): both count against the same caps and counter.
    counter = "serpapi_flights" if provider == "serpapi_hotels" else provider
    limits = {"ignav": ignav_limits, "serpapi_flights": serpapi_limits, "opensky": opensky_limits}[counter]()
    return await store.try_consume(f"quota:{counter}", "global", limits)


class _Exceeded(Exception):
    pass


class DbQuota:
    async def usage(self, scope: str, key: str, window_start: datetime) -> int:
        from sqlalchemy import select

        from app.db import session_scope
        from app.db_models import UsageCounter

        async with session_scope() as db:
            v = (
                await db.execute(
                    select(UsageCounter.count).where(
                        UsageCounter.scope == scope,
                        UsageCounter.key == key,
                        UsageCounter.window_start == window_start,
                    )
                )
            ).scalar_one_or_none()
        return int(v or 0)

    async def add(self, scope: str, key: str, window_start: datetime, amount: int) -> None:
        """Adds `amount` (e.g. tokens used) to the window's counter, creating it if needed."""
        from app.db import session_scope
        from app.db_models import UsageCounter

        if amount <= 0:
            return
        async with session_scope() as db:
            await db.execute(
                insert(UsageCounter)
                .values(scope=scope, key=key, window_start=window_start, count=amount)
                .on_conflict_do_update(
                    index_elements=["scope", "key", "window_start"],
                    set_={"count": UsageCounter.count + amount},
                )
            )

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
