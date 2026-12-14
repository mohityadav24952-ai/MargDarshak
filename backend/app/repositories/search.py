"""Queries for search_sessions, search_runs, journey_options and engine reference data."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import ChatMessage, JourneyOption, Location, SearchRun, SearchSession, TransferTime


async def get_search_session(
    db: AsyncSession, ss_id: uuid.UUID, session_id: uuid.UUID
) -> SearchSession | None:
    return (
        await db.execute(
            select(SearchSession).where(SearchSession.id == ss_id, SearchSession.session_id == session_id)
        )
    ).scalar_one_or_none()


async def latest_run(db: AsyncSession, ss_id: uuid.UUID) -> SearchRun | None:
    return (
        await db.execute(
            select(SearchRun)
            .where(SearchRun.search_session_id == ss_id)
            .order_by(SearchRun.started_at.desc().nulls_last())
            .limit(1)
        )
    ).scalar_one_or_none()


async def latest_completed_run(db: AsyncSession, ss_id: uuid.UUID) -> SearchRun | None:
    return (
        await db.execute(
            select(SearchRun)
            .where(SearchRun.search_session_id == ss_id, SearchRun.status == "completed")
            .order_by(SearchRun.started_at.desc().nulls_last())
            .limit(1)
        )
    ).scalar_one_or_none()


async def messages(db: AsyncSession, ss_id: uuid.UUID, limit: int = 50) -> list[ChatMessage]:
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.search_session_id == ss_id)
            .order_by(ChatMessage.id.desc())
            .limit(limit)
        )
    ).scalars()
    return list(reversed(list(rows)))


async def get_run_owned(
    db: AsyncSession, run_id: uuid.UUID, session_id: uuid.UUID
) -> tuple[SearchRun, SearchSession] | None:
    row = (
        await db.execute(
            select(SearchRun, SearchSession)
            .join(SearchSession, SearchSession.id == SearchRun.search_session_id)
            .where(SearchRun.id == run_id, SearchSession.session_id == session_id)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def count_running(db: AsyncSession, fresh_after: datetime) -> int:
    return (
        await db.execute(
            select(func.count())
            .select_from(SearchRun)
            .where(SearchRun.status == "running", SearchRun.heartbeat_at >= fresh_after)
        )
    ).scalar_one()


async def options_for_run(db: AsyncSession, run_id: uuid.UUID) -> list[JourneyOption]:
    return list(
        (
            await db.execute(
                select(JourneyOption)
                .where(JourneyOption.search_run_id == run_id)
                .order_by(JourneyOption.rank)
            )
        ).scalars()
    )


async def get_option_owned(
    db: AsyncSession, option_id: uuid.UUID, session_id: uuid.UUID
) -> tuple[JourneyOption, SearchRun, SearchSession] | None:
    row = (
        await db.execute(
            select(JourneyOption, SearchRun, SearchSession)
            .join(SearchRun, SearchRun.id == JourneyOption.search_run_id)
            .join(SearchSession, SearchSession.id == SearchRun.search_session_id)
            .where(JourneyOption.id == option_id, SearchSession.session_id == session_id)
        )
    ).first()
    return (row[0], row[1], row[2]) if row else None


async def mark_interrupted(db: AsyncSession, run_id: uuid.UUID, now: datetime) -> None:
    await db.execute(
        update(SearchRun)
        .where(SearchRun.id == run_id, SearchRun.status == "running")
        .values(status="failed", error="interrupted", finished_at=now)
    )


async def reference_rows(db: AsyncSession) -> tuple[list[dict], list[dict]]:
    """Cities and every member point (city_id set), plus transfer_times, as plain dicts for RefData."""
    locs = (
        await db.execute(
            select(
                Location.id,
                Location.kind,
                Location.name,
                Location.code,
                Location.city_id,
                Location.lat,
                Location.lon,
                Location.hub_rank,
                Location.has_airport,
                Location.has_major_station,
            ).where((Location.kind == "city") | (Location.city_id.is_not(None)))
        )
    ).mappings()
    tts = (
        await db.execute(
            select(
                TransferTime.from_location_id,
                TransferTime.to_location_id,
                TransferTime.minutes,
                TransferTime.provenance,
            )
        )
    ).mappings()
    return [dict(r) for r in locs], [dict(r) for r in tts]


async def known_location_ids(db: AsyncSession, ids: list[str]) -> set[str]:
    ids = [i for i in ids if i]
    if not ids:
        return set()
    return set((await db.execute(select(Location.id).where(Location.id.in_(ids)))).scalars())
