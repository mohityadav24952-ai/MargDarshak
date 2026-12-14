"""Lazy due-processing (§6.8 rule 4): run at the start of every journey, recovery and approval read.

(a) expire approvals past expires_at, (b) fire scheduled demo faults whose due_at passed, (c) kick the runner
if a step is due, (d) re-derive the journey status. No timer is ever relied on.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import Approval, DemoFault, Journey, JourneyLeg, SagaStep
from app.domain.enums import LegStatus as S
from app.domain.state_machine import LegEvent as E
from app.domain.state_machine import LegView, derive_journey_status
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo
from app.repositories import saga as saga_repo


async def refresh_status(db: AsyncSession, journey: Journey) -> str:
    # Serialise derivations on the journey row: without the lock a read that loaded the legs before a step
    # committed could write its stale status over the step's (lost update; D-022). Pending changes are flushed
    # first, then the row is reloaded, and the legs read after the lock see everything committed before it.
    await db.execute(
        select(Journey)
        .where(Journey.id == journey.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    legs = await jrepo.legs(db, journey.id, active_only=True)
    deps = await jrepo.dependencies(db, [x.id for x in legs])
    case = await jrepo.open_case(db, journey.id)
    st = derive_journey_status(
        [LegView(str(x.id), S(x.status), x.arrive_at) for x in legs],
        [(str(d.upstream_leg_id), str(d.downstream_leg_id)) for d in deps],
        open_case=case is not None,
        now=clock.now(),
    )
    await jrepo.touch_journey(db, journey, str(st), clock.now())
    return str(st)


async def expire_approvals(db: AsyncSession, journey: Journey) -> int:
    from app.booking.approvals import is_expired

    now = clock.now()
    n = 0
    for a in await jrepo.pending_approvals(db, journey.id):
        if not is_expired(a, now):
            continue
        a.status, a.decided_at = "EXPIRED", now
        n += 1
        await brepo.add_event(
            db,
            journey.id,
            "APPROVAL_EXPIRED",
            "system",
            saga_id=a.saga_id,
            payload={"approval_id": str(a.id), "kind": a.kind},
        )
        await apply_decline(db, journey, a, actor="system")
    return n


async def apply_decline(db: AsyncSession, journey: Journey, a: Approval, actor: str) -> None:
    """Rejected or expired approval: put legs back and skip the waiting step (§6.2, §6.6)."""
    from app.booking import saga as saga_mod
    from app.booking import steps as steps_mod

    now = clock.now()
    if a.kind == "CANCEL_CONFIRMED":
        for x in a.summary.get("legs", []):
            leg = await db.get(JourneyLeg, uuid.UUID(x["leg_id"]))
            if leg:
                await steps_mod.decline_cancellation(db, journey, leg, a, actor)
    elif a.kind == "PRICE_INCREASE":
        leg = await db.get(JourneyLeg, uuid.UUID(a.summary["leg_id"]))
        if leg and leg.status == S.AWAITING_APPROVAL:
            await steps_mod.leg_transition(
                db,
                journey,
                leg,
                E.PRICE_DECLINED,
                actor,
                saga_id=a.saga_id,
                payload={"approval_id": str(a.id), "decision": a.status},
            )
        step = (await db.execute(select(SagaStep).where(SagaStep.approval_id == a.id))).scalar_one_or_none()
        if step and step.status == "WAITING_APPROVAL":
            step.status, step.updated_at = "SKIPPED", now
        if a.saga_id:
            from app.db_models import SagaExecution

            saga = await db.get(SagaExecution, a.saga_id)
            if saga:
                await db.flush()
                await saga_mod.settle(db, saga, now)
    elif a.kind == "RECOVERY_PLAN":
        from app.services import recovery_service

        await recovery_service.on_plan_declined(db, journey, a)


async def fire_scheduled_faults(db: AsyncSession, journey: Journey) -> int:
    """DISRUPT_AFTER_CONFIRM with due_at ≤ now fires on the first read after that time (§11.4)."""
    if not journey.is_demo:
        return 0
    now = clock.now()
    rows = (
        (
            await db.execute(
                select(DemoFault)
                .where(
                    DemoFault.journey_id == journey.id,
                    DemoFault.due_at.is_not(None),
                    DemoFault.due_at <= now,
                    DemoFault.remaining_uses > 0,
                )
                .with_for_update(skip_locked=True)
            )
        )
        .scalars()
        .all()
    )
    fired = 0
    for f in rows:
        f.remaining_uses -= 1
        f.fired_at = now
        if f.fault_type == "DISRUPT_AFTER_CONFIRM":
            seq = int((f.target or {}).get("leg_seq", 0))
            leg = next((x for x in await jrepo.legs(db, journey.id, active_only=True) if x.seq == seq), None)
            if leg is not None and leg.status == S.CONFIRMED:
                await disrupt_leg(
                    db, journey, leg, actor="demo_injector", reason="Operator cancelled the service (demo)"
                )
                fired += 1
    return fired


async def disrupt_leg(db: AsyncSession, journey: Journey, leg: JourneyLeg, actor: str, reason: str) -> None:
    from app.booking import steps as steps_mod

    await steps_mod.leg_transition(db, journey, leg, E.DISRUPTED, actor, payload={"reason": reason})
    brepo.notify(
        db,
        session_id=journey.session_id,
        journey_id=journey.id,
        kind="LEG_DISRUPTED",
        severity="critical",
        title=f"Leg {leg.seq} was cancelled by the operator",
        body=reason,
        is_demo=journey.is_demo,
    )
    await db.flush()
    from app.services import recovery_service

    await recovery_service.open_case(db, journey, trigger_leg_id=leg.id, reason=reason)


async def process_due(db: AsyncSession, journey: Journey, registry=None) -> str:
    await expire_approvals(db, journey)
    await fire_scheduled_faults(db, journey)
    st = await refresh_status(db, journey)
    await db.commit()
    due_at = await saga_repo.any_due_within(db, clock.now())
    if due_at is not None:
        from app.booking import runner

        runner.kick(registry)
    return st


async def on_leg_failed(db: AsyncSession, journey: Journey, leg_id: uuid.UUID) -> None:
    """A BOOK step failed: open (or attach to) the journey's recovery case (§6.7, §7), in the caller's
    transaction (open_case commits the failure and the case together)."""
    from app.services import recovery_service

    await recovery_service.open_case(db, journey, trigger_leg_id=leg_id, reason="booking failed")
