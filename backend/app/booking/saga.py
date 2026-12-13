"""Saga planning and status (§6.3, §6.7). Plain code; the runner executes steps (steps.py)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import SagaExecution, SagaStep
from app.errors import SagaActive
from app.repositories import saga as saga_repo

# Book-all order by scarcity (§6.7): flights, hotel, trains (handoff), buses.
SCARCITY = {"FLIGHT": 0, "HOTEL": 1, "TRAIN": 2, "BUS": 3, "CAB": 4}
TERMINAL_STEP = {"SUCCEEDED", "FAILED", "SKIPPED", "NEEDS_ATTENTION"}
RUNNABLE_STEP = {"PENDING", "RUNNING", "UNKNOWN", "RECONCILING"}


def step_key(journey_id, leg_id, action: str, attempt_no: int) -> str:
    """sha256(journey_id, leg_id, action, attempt_no) (§6.4); unique in saga_steps and passed to the supplier."""
    raw = f"{journey_id}|{leg_id}|{action}|{attempt_no}"
    return hashlib.sha256(raw.encode()).hexdigest()


def status_for(kind: str, steps: list[tuple[str, str] | tuple[str, str, bool]]) -> str:
    """Saga status from (action, status) of its steps (§6.3, §6.9 step 6):
    runnable step → RUNNING; failed BOOK in a BOOK/RECOVERY saga → RECOVERY_NEEDED; failed cancellation,
    approval wait or a step needing the user → PAUSED (later steps stay PENDING until the user decides);
    otherwise COMPLETED."""
    steps = [(x[0], x[1]) if len(x) == 2 or not x[2] else (x[0], "HANDOFF") for x in steps]
    statuses = {st for _, st in steps}
    if any(a == "BOOK_LEG" and st == "FAILED" for a, st in steps) and kind in ("BOOK", "RECOVERY"):
        return "RECOVERY_NEEDED"
    blocked = statuses & {"WAITING_APPROVAL", "NEEDS_ATTENTION"} or any(
        a == "CANCEL_BOOKING" and st == "FAILED" for a, st in steps
    )
    if statuses & RUNNABLE_STEP:
        # a pending step behind a blocker cannot run: the saga is paused, not running
        return "PAUSED" if blocked and _blocked_first(steps) else "RUNNING"
    if blocked:
        return "PAUSED"
    return "COMPLETED"


def _blocked_first(steps: list[tuple[str, str]]) -> bool:
    for a, st in steps:
        if st in ("WAITING_APPROVAL", "NEEDS_ATTENTION") or (a == "CANCEL_BOOKING" and st == "FAILED"):
            return True
        if st in RUNNABLE_STEP:
            return False
    return False


async def create(
    db: AsyncSession, journey_id: uuid.UUID, kind: str, trigger: dict[str, Any], now: datetime
) -> SagaExecution:
    """Insert under the one-active-saga partial unique index; a concurrent second Saga → 409 SAGA_ACTIVE."""
    saga = SagaExecution(
        id=uuid.uuid4(),
        journey_id=journey_id,
        kind=kind,
        status="RUNNING",
        trigger=trigger,
        created_at=now,
        updated_at=now,
    )
    db.add(saga)
    try:
        async with db.begin_nested():
            await db.flush()
    except IntegrityError as e:
        raise SagaActive() from e
    return saga


def add_step(
    db: AsyncSession,
    saga: SagaExecution,
    seq: int,
    action: str,
    leg_id: uuid.UUID | None,
    key: str,
    now: datetime,
    *,
    status: str = "PENDING",
    booking_id: uuid.UUID | None = None,
    approval_id: uuid.UUID | None = None,
    is_compensation: bool = False,
    max_attempts: int = 3,
    result: dict | None = None,
) -> SagaStep:
    st = SagaStep(
        id=uuid.uuid4(),
        saga_id=saga.id,
        seq=seq,
        action=action,
        leg_id=leg_id,
        booking_id=booking_id,
        approval_id=approval_id,
        is_compensation=is_compensation,
        idempotency_key=key,
        status=status,
        attempts=0,
        max_attempts=max_attempts,
        next_attempt_at=now,
        result=result,
        created_at=now,
        updated_at=now,
    )
    db.add(st)
    return st


async def settle(db: AsyncSession, saga: SagaExecution, now: datetime) -> str:
    steps = await saga_repo.steps(db, saga.id)
    new = status_for(saga.kind, [(s.action, s.status, bool((s.result or {}).get("handoff"))) for s in steps])
    if saga.status in ("SUPERSEDED", "COMPENSATED", "FAILED"):
        return saga.status
    if new != saga.status:
        saga.status = new
        saga.version += 1
    saga.updated_at = now
    if new == "RECOVERY_NEEDED":  # stop: later pending steps are skipped, confirmed legs stay confirmed
        for s in steps:
            if s.status == "PENDING":
                s.status, s.updated_at = "SKIPPED", now
    return new


async def supersede(db: AsyncSession, saga: SagaExecution, now: datetime, reason: str) -> None:
    """§6.7: PENDING/WAITING_APPROVAL steps → SKIPPED, a RUNNING step may finish, Saga → SUPERSEDED."""
    await db.execute(
        update(SagaStep)
        .where(SagaStep.saga_id == saga.id, SagaStep.status.in_(("PENDING", "WAITING_APPROVAL")))
        .values(status="SKIPPED", updated_at=now, error={"reason": reason})
    )
    saga.status = "SUPERSEDED"
    saga.version += 1
    saga.updated_at = now
