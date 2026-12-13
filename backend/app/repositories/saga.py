"""saga_executions / saga_steps queries, including the runner's due-step claim (FOR UPDATE SKIP LOCKED)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import exists, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import SagaExecution, SagaStep

ACTIVE = ("RUNNING", "PAUSED", "RECOVERY_NEEDED")
OPEN_STEP = ("PENDING", "WAITING_APPROVAL", "RUNNING", "UNKNOWN", "RECONCILING")
DUE_STEP = ("PENDING", "UNKNOWN", "RECONCILING", "RUNNING")


async def active_saga(db: AsyncSession, journey_id: uuid.UUID) -> SagaExecution | None:
    return (
        await db.execute(
            select(SagaExecution).where(
                SagaExecution.journey_id == journey_id, SagaExecution.status.in_(ACTIVE)
            )
        )
    ).scalar_one_or_none()


async def steps(db: AsyncSession, saga_id: uuid.UUID) -> list[SagaStep]:
    return list(
        (
            await db.execute(select(SagaStep).where(SagaStep.saga_id == saga_id).order_by(SagaStep.seq))
        ).scalars()
    )


async def steps_for_journey(db: AsyncSession, journey_id: uuid.UUID) -> list[SagaStep]:
    return list(
        (
            await db.execute(
                select(SagaStep)
                .join(SagaExecution, SagaExecution.id == SagaStep.saga_id)
                .where(SagaExecution.journey_id == journey_id)
                .order_by(SagaStep.created_at)
            )
        ).scalars()
    )


CLAIM_SQL = text(
    """
    SELECT s.id FROM saga_steps s JOIN saga_executions e ON e.id = s.saga_id
    WHERE e.status = 'RUNNING'
      AND s.status IN ('PENDING','UNKNOWN','RECONCILING','RUNNING')
      AND s.next_attempt_at <= :now
      AND (s.lease_until IS NULL OR s.lease_until < :now)
      AND NOT EXISTS (SELECT 1 FROM saga_steps p WHERE p.saga_id = s.saga_id AND p.seq < s.seq
                      AND p.status IN ('PENDING','WAITING_APPROVAL','RUNNING','UNKNOWN','RECONCILING'))
    ORDER BY s.next_attempt_at
    LIMIT 1
    FOR UPDATE OF s SKIP LOCKED
    """
)


async def claim_due(db: AsyncSession, now: datetime, lease_s: int = 60) -> SagaStep | None:
    sid = (await db.execute(CLAIM_SQL, {"now": now})).scalar_one_or_none()
    if sid is None:
        return None
    step = await db.get(SagaStep, sid)
    from datetime import timedelta

    step.lease_until = now + timedelta(seconds=lease_s)
    step.updated_at = now
    return step


async def any_due_within(db: AsyncSession, horizon: datetime) -> datetime | None:
    """Earliest next_attempt_at of a runnable step, if within the horizon (runner keep-alive, §6.8 rule 2)."""
    row = (
        await db.execute(
            select(SagaStep.next_attempt_at)
            .join(SagaExecution, SagaExecution.id == SagaStep.saga_id)
            .where(
                SagaExecution.status == "RUNNING",
                SagaStep.status.in_(DUE_STEP),
                SagaStep.next_attempt_at <= horizon,
            )
            .order_by(SagaStep.next_attempt_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    return row


async def expired_running(db: AsyncSession, now: datetime) -> list[SagaStep]:
    return list(
        (
            await db.execute(select(SagaStep).where(SagaStep.status == "RUNNING", SagaStep.lease_until < now))
        ).scalars()
    )


async def has_open_steps(db: AsyncSession, saga_id: uuid.UUID) -> bool:
    return (
        await db.execute(select(exists().where(SagaStep.saga_id == saga_id, SagaStep.status.in_(OPEN_STEP))))
    ).scalar_one()
