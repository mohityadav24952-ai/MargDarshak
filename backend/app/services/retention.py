"""Data retention (§7.4). Run lazily by the first request after midnight IST (in-memory date check, so no DB
query on other requests) and by scripts/purge_old_data.py. A usage_counters row makes it once per day across
instances. Deletes only by age; booking facts of live journeys are kept with the journey."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

import structlog
from sqlalchemy import text

from app import clock

log = structlog.get_logger()

RULES: list[tuple[str, str]] = [
    ("sessions_inactive_14d", "DELETE FROM app_sessions WHERE last_seen_at < :now - interval '14 days'"),
    (
        "travellers_7d_after_journey",
        "DELETE FROM journey_travellers t USING journeys j WHERE t.journey_id = j.id "
        "AND j.end_at IS NOT NULL AND j.end_at < :now - interval '7 days'",
    ),
    ("chat_messages_7d", "DELETE FROM chat_messages WHERE created_at < :now - interval '7 days'"),
    (
        "options_without_journey_3d",
        "DELETE FROM search_runs r WHERE r.started_at < :now - interval '3 days' AND NOT EXISTS ("
        "SELECT 1 FROM journey_options o JOIN journeys j ON j.source_option_id = o.id WHERE o.search_run_id = r.id)",
    ),
    ("idempotency_24h", "DELETE FROM api_idempotency WHERE created_at < :now - interval '24 hours'"),
    ("sim_ledger_14d", "DELETE FROM sim_ledger WHERE created_at < :now - interval '14 days'"),
    ("provider_cache_expired", "DELETE FROM provider_cache WHERE expires_at < :now"),
    (
        "usage_counters_2d",
        "DELETE FROM usage_counters WHERE window_start < :now - interval '2 days' "
        "AND window_start > timestamptz '1970-01-02'",
    ),  # lifetime quota rows use the epoch window
]

_last_day: date | None = None
_tasks: set[asyncio.Task] = set()


def ist_day(now: datetime) -> date:
    from app.route_engine.timetable import IST

    return now.astimezone(IST).date()


def due(now: datetime) -> bool:
    return _last_day != ist_day(now)


async def purge(now: datetime | None = None) -> dict[str, int]:
    from app.db import session_scope

    now = now or clock.now()
    out: dict[str, int] = {}
    async with session_scope() as db:
        for name, sql in RULES:
            res = await db.execute(text(sql), {"now": now})
            out[name] = res.rowcount or 0
    log.info("retention_purge", **out)
    return out


async def _claim_today(now: datetime) -> bool:
    from app.providers.quota import DbQuota

    day = datetime.combine(ist_day(now), datetime.min.time(), tzinfo=now.tzinfo)
    return await DbQuota().try_consume("retention", "daily", [(day, 1)])


async def _run(now: datetime) -> None:
    try:
        if await _claim_today(now):
            await purge(now)
    except Exception:  # noqa: BLE001 — retention must never break a request; tomorrow retries
        log.exception("retention_failed")


def maybe_run() -> None:
    """Cheap per-request hook: an in-memory date check; spawns the purge once per IST day."""
    global _last_day
    now = clock.now()
    if not due(now):
        return
    _last_day = ist_day(now)
    try:
        t = asyncio.get_running_loop().create_task(_run(now))
    except RuntimeError:
        return
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


def _reset_for_tests(day: date | None = None) -> None:
    global _last_day
    _last_day = day


_ = timedelta
