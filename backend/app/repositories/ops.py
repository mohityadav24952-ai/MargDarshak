"""Query functions for sessions, usage_counters, api_idempotency, notifications, provider_cache."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import ApiIdempotency, AppSession, Notification, UsageCounter


async def get_session_by_token_hash(db: AsyncSession, token_hash: bytes) -> AppSession | None:
    return (
        await db.execute(select(AppSession).where(AppSession.token_hash == token_hash))
    ).scalar_one_or_none()


async def get_session_by_user(db: AsyncSession, user_id: uuid.UUID) -> AppSession | None:
    return (await db.execute(select(AppSession).where(AppSession.user_id == user_id))).scalar_one_or_none()


async def create_session(
    db: AsyncSession,
    *,
    token_hash: bytes | None,
    user_id: uuid.UUID | None,
    demo_mode: bool,
    ip_hash: bytes | None = None,
) -> AppSession:
    now = clock.now()
    s = AppSession(
        id=uuid.uuid4(),
        token_hash=token_hash,
        user_id=user_id,
        demo_mode=demo_mode,
        preferences={},
        ip_hash=ip_hash,
        created_at=now,
        last_seen_at=now,
    )
    db.add(s)
    await db.flush()
    return s


async def touch_session(db: AsyncSession, session_id: uuid.UUID) -> None:
    await db.execute(update(AppSession).where(AppSession.id == session_id).values(last_seen_at=clock.now()))


async def increment_counter(
    db: AsyncSession, scope: str, key: str, window_start: datetime, by: int = 1
) -> int:
    stmt = (
        insert(UsageCounter)
        .values(scope=scope, key=key, window_start=window_start, count=by)
        .on_conflict_do_update(
            index_elements=["scope", "key", "window_start"], set_={"count": UsageCounter.count + by}
        )
        .returning(UsageCounter.count)
    )
    count = (await db.execute(stmt)).scalar_one()
    await db.commit()
    return count


async def get_counter(db: AsyncSession, scope: str, key: str, window_start: datetime) -> int:
    row = (
        await db.execute(
            select(UsageCounter.count).where(
                UsageCounter.scope == scope,
                UsageCounter.key == key,
                UsageCounter.window_start == window_start,
            )
        )
    ).scalar_one_or_none()
    return row or 0


async def get_idempotency(db: AsyncSession, session_id: uuid.UUID, key: str) -> ApiIdempotency | None:
    return (
        await db.execute(
            select(ApiIdempotency).where(ApiIdempotency.session_id == session_id, ApiIdempotency.key == key)
        )
    ).scalar_one_or_none()


async def reserve_idempotency(
    db: AsyncSession, session_id: uuid.UUID, key: str, endpoint: str, request_hash: str
) -> bool:
    stmt = (
        insert(ApiIdempotency)
        .values(
            session_id=session_id,
            key=key,
            endpoint=endpoint,
            request_hash=request_hash,
            created_at=clock.now(),
        )
        .on_conflict_do_nothing()
        .returning(ApiIdempotency.key)
    )
    return (await db.execute(stmt)).scalar_one_or_none() is not None


async def complete_idempotency(
    db: AsyncSession, session_id: uuid.UUID, key: str, status_code: int, body: Any
) -> None:
    await db.execute(
        update(ApiIdempotency)
        .where(ApiIdempotency.session_id == session_id, ApiIdempotency.key == key)
        .values(status_code=status_code, response_body=body)
    )


async def release_stale_idempotency(
    db: AsyncSession, session_id: uuid.UUID, key: str, older_than: datetime
) -> bool:
    """Delete an unfinished reservation older than `older_than` (its request died with the process)."""
    res = await db.execute(
        delete(ApiIdempotency).where(
            ApiIdempotency.session_id == session_id,
            ApiIdempotency.key == key,
            ApiIdempotency.status_code.is_(None),
            ApiIdempotency.created_at < older_than,
        )
    )
    return bool(res.rowcount)


async def delete_idempotency(db: AsyncSession, session_id: uuid.UUID, key: str) -> None:
    await db.execute(
        delete(ApiIdempotency).where(ApiIdempotency.session_id == session_id, ApiIdempotency.key == key)
    )


async def add_notification(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    journey_id: uuid.UUID | None,
    kind: str,
    severity: str,
    title: str,
    body: str,
    is_demo: bool,
) -> Notification:
    n = Notification(
        session_id=session_id,
        journey_id=journey_id,
        kind=kind,
        severity=severity,
        title=title,
        body=body,
        is_demo=is_demo,
        created_at=clock.now(),
    )
    db.add(n)
    await db.flush()
    return n
