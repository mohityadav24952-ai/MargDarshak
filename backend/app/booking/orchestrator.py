"""Booking use cases (§6): book one leg, book all, handoff opened/confirmed, cancel → approval, decisions.

Transactions and Saga exclusivity live here; adapters are reached only through saga steps (never directly).
Every POST is idempotent at the API layer; the click is the consent (BOOK_REQUESTED event with the price shown).
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.booking import approvals as appr
from app.booking import saga as saga_mod
from app.booking import steps as steps_mod
from app.db_models import Approval, Booking, Journey, JourneyLeg, SagaExecution, SagaStep
from app.domain.enums import LegStatus as S
from app.domain.state_machine import LegEvent as E
from app.errors import ApprovalInvalid, Conflict, LegNotBookable, NotFound, SagaActive, ValidationFailed
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo
from app.repositories import saga as saga_repo
from app.services import due

BOOKABLE = {S.NOT_STARTED, S.FAILED}

# A supplier reference as printed on a ticket: PNR, booking ID or confirmation code. Letters, digits and simple
# separators, at least one digit, so a filler word ("done", "ok", "yes") is never stored as a confirmation.
_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 /_-]{2,63}$")


def clean_reference(reference: str | None) -> str:
    ref = (reference or "").strip()
    if not ref:
        raise ValidationFailed("Enter the booking reference from the supplier.")
    if not _REF_RE.fullmatch(ref) or not any(c.isdigit() for c in ref):
        raise ValidationFailed(
            "That does not look like a booking reference. Copy the PNR or booking ID from the supplier's "
            "confirmation (letters and digits, for example 4512367890 or TS7K2M91).",
            details={"field": "reference"},
        )
    return ref


async def _ensure_travellers(db: AsyncSession, journey: Journey) -> None:
    if len(await jrepo.travellers(db, journey.id)) < journey.passengers:
        raise LegNotBookable(
            "Add traveller details before booking.", details={"reason": "TRAVELLERS_REQUIRED"}
        )


async def _free_saga_slot(db: AsyncSession, journey: Journey) -> None:
    """One active Saga per journey. A Saga that stopped with RECOVERY_NEEDED is superseded by a new user action
    (retry or book) when no recovery case is executing; RUNNING/PAUSED Sagas → 409 SAGA_ACTIVE."""
    active = await saga_repo.active_saga(db, journey.id)
    if active is None:
        return
    case = await jrepo.open_case(db, journey.id)
    if active.status == "RECOVERY_NEEDED" and (case is None or case.status in ("OPEN", "OPTIONS_READY")):
        await saga_mod.supersede(db, active, clock.now(), "new booking action")
        await db.flush()
        return
    raise SagaActive()


def _price_shown(leg: JourneyLeg) -> dict[str, Any]:
    return {
        "min_minor": leg.price_min_minor,
        "max_minor": leg.price_max_minor,
        "provenance": (leg.provenance or {}).get("price"),
    }


async def _attempt_no(db: AsyncSession, leg: JourneyLeg, action: str) -> int:
    from sqlalchemy import func, select

    n = (
        await db.execute(
            select(func.count())
            .select_from(SagaStep)
            .where(SagaStep.leg_id == leg.id, SagaStep.action == action)
        )
    ).scalar_one()
    return n + 1


async def _start_handoff(db, journey, leg, saga=None, step=None) -> None:
    await steps_mod.leg_transition(
        db,
        journey,
        leg,
        E.HANDOFF_STARTED,
        "user",
        saga_id=saga.id if saga else None,
        step_id=step.id if step else None,
        payload={"handoff_url": leg.handoff_url},
    )


async def book_leg(db: AsyncSession, journey: Journey, leg_id: uuid.UUID) -> dict:
    leg = await jrepo.leg(db, leg_id, journey.id)
    if leg is None or not leg.is_active:
        raise NotFound("Leg not found.")
    if leg.status not in BOOKABLE:
        raise LegNotBookable(details={"status": leg.status})
    await _ensure_travellers(db, journey)
    now = clock.now()
    if leg.status == S.FAILED:  # retry the same offer as a new attempt (§6.2)
        await steps_mod.leg_transition(db, journey, leg, E.RETRY, "user")
    await brepo.add_event(
        db, journey.id, "BOOK_REQUESTED", "user", leg_id=leg.id, payload={"price_shown": _price_shown(leg)}
    )
    if leg.booking_mode == "HANDOFF":
        await _start_handoff(db, journey, leg)
        await due.refresh_status(db, journey)
        await db.commit()
        return {"leg_id": leg.id, "status": leg.status, "saga_id": None, "handoff_url": leg.handoff_url}
    await _free_saga_slot(db, journey)
    saga = await saga_mod.create(db, journey.id, "BOOK", {"type": "book_leg", "leg_id": str(leg.id)}, now)
    key = saga_mod.step_key(journey.id, leg.id, "BOOK_LEG", await _attempt_no(db, leg, "BOOK_LEG"))
    saga_mod.add_step(db, saga, 1, "BOOK_LEG", leg.id, key, now)
    await due.refresh_status(db, journey)
    await db.commit()  # persist before execute (§6.8 rule 1)
    from app.booking import runner

    runner.kick()
    return {"leg_id": leg.id, "status": leg.status, "saga_id": saga.id, "handoff_url": None}


async def book_all(db: AsyncSession, journey: Journey) -> dict:
    await _ensure_travellers(db, journey)
    legs = [x for x in await jrepo.legs(db, journey.id, active_only=True) if x.status == S.NOT_STARTED]
    if not legs:
        raise LegNotBookable("No leg is waiting to be booked.")
    await _free_saga_slot(db, journey)
    now = clock.now()
    saga = await saga_mod.create(db, journey.id, "BOOK", {"type": "book_all"}, now)
    ordered = sorted(legs, key=lambda x: (saga_mod.SCARCITY.get(x.mode, 9), x.seq))
    await brepo.add_event(
        db,
        journey.id,
        "BOOK_ALL_REQUESTED",
        "user",
        saga_id=saga.id,
        payload={
            "legs": [{"leg_id": str(x.id), "seq": x.seq, "price_shown": _price_shown(x)} for x in ordered]
        },
    )
    for i, leg in enumerate(ordered, start=1):
        key = saga_mod.step_key(journey.id, leg.id, "BOOK_LEG", await _attempt_no(db, leg, "BOOK_LEG"))
        if leg.booking_mode == "HANDOFF":
            step = saga_mod.add_step(
                db,
                saga,
                i,
                "BOOK_LEG",
                leg.id,
                key,
                now,
                status="NEEDS_ATTENTION",
                result={
                    "handoff": True,
                    "handoff_url": leg.handoff_url,
                    "instruction": "Book on the supplier site, then report the reference.",
                },
            )
            await db.flush()
            await _start_handoff(db, journey, leg, saga, step)
        else:
            saga_mod.add_step(db, saga, i, "BOOK_LEG", leg.id, key, now)
    await db.flush()
    await saga_mod.settle(db, saga, now)
    await due.refresh_status(db, journey)
    await db.commit()
    from app.booking import runner

    runner.kick()
    return {"saga_id": saga.id, "steps": len(ordered)}


async def handoff_opened(db: AsyncSession, journey: Journey, leg_id: uuid.UUID) -> JourneyLeg:
    leg = await jrepo.leg(db, leg_id, journey.id)
    if leg is None:
        raise NotFound("Leg not found.")
    if leg.status == S.HANDOFF_REQUIRED:
        await steps_mod.leg_transition(
            db, journey, leg, E.HANDOFF_OPENED, "user", payload={"url": leg.handoff_url}
        )
    elif leg.status == S.CANCELLING:
        await brepo.add_event(db, journey.id, "HANDOFF_CANCEL_OPENED", "user", leg_id=leg.id)
    else:
        raise LegNotBookable(details={"status": leg.status})
    await due.refresh_status(db, journey)
    await db.commit()
    return leg


async def handoff_confirm(
    db: AsyncSession, journey: Journey, leg_id: uuid.UUID, outcome: str, reference: str | None
) -> JourneyLeg:
    """User-reported outcome of a handoff (booking or cancellation) → CONFIRMED with USER_REPORTED source (§6.7)."""
    leg = await jrepo.leg(db, leg_id, journey.id)
    if leg is None:
        raise NotFound("Leg not found.")
    now = clock.now()
    if outcome == "booked":
        reference = clean_reference(reference)
        if leg.status == S.HANDOFF_REQUIRED:
            await steps_mod.leg_transition(db, journey, leg, E.HANDOFF_OPENED, "user")
        if leg.status != S.AWAITING_EXTERNAL_CONFIRMATION:
            raise LegNotBookable(details={"status": leg.status})
        b = Booking(
            id=uuid.uuid4(),
            leg_id=leg.id,
            attempt_no=await brepo.next_attempt_no(db, leg.id),
            executor_provider_id=None,
            idempotency_key=f"user:{uuid.uuid4().hex}",
            status="CONFIRMED",
            confirmation_source="USER_REPORTED",
            supplier_ref=reference,
            price_basis={"reported_by_user": True},
            requested_at=now,
            confirmed_at=now,
        )
        db.add(b)
        await db.flush()
        await steps_mod.leg_transition(
            db,
            journey,
            leg,
            E.USER_REPORTED_CONFIRMED,
            "user",
            booking_id=b.id,
            payload={"confirmation_source": "USER_REPORTED"},
            active_booking_id=b.id,
        )
        await _close_attention_steps(db, leg, "SUCCEEDED")
    elif outcome == "not_booked":
        if leg.status == S.HANDOFF_REQUIRED:
            await steps_mod.leg_transition(db, journey, leg, E.HANDOFF_OPENED, "user")
        await steps_mod.leg_transition(
            db, journey, leg, E.STATUS_NOT_BOOKED, "user", payload={"reported_by_user": True}
        )
        await _close_attention_steps(db, leg, "FAILED")
    elif outcome == "cancelled":
        if leg.status != S.CANCELLING:
            raise LegNotBookable(details={"status": leg.status})
        if leg.active_booking_id:
            b = await db.get(Booking, leg.active_booking_id)
            b.status, b.cancelled_at = "CANCELLED", now
        await steps_mod.leg_transition(
            db,
            journey,
            leg,
            E.CANCEL_CONFIRMED,
            "user",
            payload={"reported_by_user": True, "reference": reference},
        )
        await _close_attention_steps(db, leg, "SUCCEEDED")
    else:
        raise ValidationFailed("Unknown outcome.")
    await due.refresh_status(db, journey)
    await db.commit()
    return leg


async def _close_attention_steps(db, leg: JourneyLeg, status: str) -> None:
    from sqlalchemy import select

    rows = (
        await db.execute(
            select(SagaStep).where(SagaStep.leg_id == leg.id, SagaStep.status == "NEEDS_ATTENTION")
        )
    ).scalars()
    for s in rows:
        s.status, s.updated_at = status, clock.now()
        saga = await db.get(SagaExecution, s.saga_id)
        await db.flush()
        await saga_mod.settle(db, saga, clock.now())


def estimate_cancel(booking: Booking | None, leg: JourneyLeg) -> dict[str, Any]:
    from datetime import datetime

    from app.providers.simulated.supplier import fee_for

    if booking is None or booking.amount_minor is None or booking.confirmation_source == "USER_REPORTED":
        return {
            "amount_minor": booking.amount_minor if booking else None,
            "fee_minor": None,
            "refund_minor": None,
            "fee_note": "Fee depends on the supplier's rules; check on their site.",
        }
    rules = (booking.fare_rules or {}).get("cancellation") or []
    dep = leg.depart_at if isinstance(leg.depart_at, datetime) else None
    fee = fee_for(rules, booking.amount_minor, dep, clock.now()) if rules else None
    return {
        "amount_minor": booking.amount_minor,
        "fee_minor": fee,
        "refund_minor": booking.amount_minor - fee if fee is not None else None,
        "fee_note": "Simulated fee (demo)" if booking.confirmation_source == "SIMULATED" else None,
    }


async def request_cancel(db: AsyncSession, journey: Journey, leg_id: uuid.UUID) -> Approval:
    """CONFIRMED/DISRUPTED → CANCELLATION_PENDING_APPROVAL + approval with the exact action set (§6.6)."""
    leg = await jrepo.leg(db, leg_id, journey.id)
    if leg is None:
        raise NotFound("Leg not found.")
    if leg.status == S.CANCEL_FAILED:  # manual retry of a failed cancellation
        return await retry_cancel(db, journey, leg)
    if leg.status not in (S.CONFIRMED, S.DISRUPTED):
        raise LegNotBookable(
            "Only confirmed or disrupted legs can be cancelled.", details={"status": leg.status}
        )
    booking = await db.get(Booking, leg.active_booking_id) if leg.active_booking_id else None
    est = estimate_cancel(booking, leg)
    summary = {
        "kind": "CANCEL_CONFIRMED",
        "journey_id": str(journey.id),
        "legs": [
            {
                "leg_id": str(leg.id),
                "seq": leg.seq,
                "mode": leg.mode,
                "booking_id": str(booking.id) if booking else None,
                "supplier_ref": booking.supplier_ref if booking else None,
                "prior_status": leg.status,
                "confirmation_source": booking.confirmation_source if booking else None,
                **est,
            }
        ],
    }
    a = appr.new_approval(journey.id, "CANCEL_CONFIRMED", summary, clock.now())
    db.add(a)
    await db.flush()
    await steps_mod.leg_transition(
        db, journey, leg, E.CANCEL_REQUESTED, "user", payload={"approval_id": str(a.id)}
    )
    await due.refresh_status(db, journey)
    await db.commit()
    return a


async def retry_cancel(db: AsyncSession, journey: Journey, leg: JourneyLeg) -> Approval:
    """Manual retry of a CANCEL_FAILED leg. Inside a paused Saga the failed step is re-armed in place (same key,
    cancel is idempotent), so the replacement bookings behind it run only after the cancellation succeeds."""
    from sqlalchemy import select

    active = await saga_repo.active_saga(db, journey.id)
    if active is not None and active.status == "PAUSED":
        failed = next(
            (
                s
                for s in await saga_repo.steps(db, active.id)
                if s.leg_id == leg.id and s.action == "CANCEL_BOOKING" and s.status == "FAILED"
            ),
            None,
        )
        if failed is not None:
            now = clock.now()
            await steps_mod.leg_transition(
                db, journey, leg, E.CANCEL_RETRY, "user", saga_id=active.id, step_id=failed.id
            )
            failed.status, failed.attempts, failed.next_attempt_at, failed.error, failed.updated_at = (
                "PENDING",
                0,
                now,
                None,
                now,
            )
            await db.flush()
            await saga_mod.settle(db, active, now)
            await due.refresh_status(db, journey)
            await db.commit()
            from app.booking import runner

            runner.kick()
            return await db.get(Approval, failed.approval_id)

    a = (
        (
            await db.execute(
                select(Approval)
                .where(
                    Approval.journey_id == journey.id,
                    Approval.kind == "CANCEL_CONFIRMED",
                    Approval.status == "APPROVED",
                )
                .order_by(Approval.created_at.desc())
            )
        )
        .scalars()
        .first()
    )
    if a is None or not any(x["leg_id"] == str(leg.id) for x in a.summary.get("legs", [])):
        raise Conflict("No approved cancellation to retry; request the cancellation again.")
    await _free_saga_slot_for_cancel(db, journey)
    now = clock.now()
    saga = await saga_mod.create(
        db, journey.id, "CANCEL", {"type": "retry_cancel", "approval_id": str(a.id)}, now
    )
    await steps_mod.leg_transition(db, journey, leg, E.CANCEL_RETRY, "user")
    key = saga_mod.step_key(
        journey.id, leg.id, "CANCEL_BOOKING", await _attempt_no(db, leg, "CANCEL_BOOKING")
    )
    saga_mod.add_step(
        db,
        saga,
        1,
        "CANCEL_BOOKING",
        leg.id,
        key,
        now,
        approval_id=a.id,
        is_compensation=True,
        max_attempts=4,
    )
    await db.commit()
    from app.booking import runner

    runner.kick()
    return a


async def _free_saga_slot_for_cancel(db, journey) -> None:
    active = await saga_repo.active_saga(db, journey.id)
    if active is None:
        return
    if active.status in ("PAUSED", "RECOVERY_NEEDED") and not await saga_repo.has_open_steps(db, active.id):
        await saga_mod.supersede(db, active, clock.now(), "cancellation")
        await db.flush()
        return
    raise SagaActive()


async def decide(
    db: AsyncSession, journey: Journey, a: Approval, decision: str, echoed_hash: str
) -> Approval:
    now = clock.now()
    if a.status == "PENDING" and appr.is_expired(a, now):
        a.status, a.decided_at = "EXPIRED", now
        await due.apply_decline(db, journey, a, actor="system")
        await due.refresh_status(db, journey)
        await db.commit()
        raise ApprovalInvalid("This approval expired; nothing was changed.")
    if a.status != "PENDING":
        raise ApprovalInvalid(details={"status": a.status})
    if echoed_hash != a.payload_hash or appr.payload_hash(a.summary) != a.payload_hash:
        raise ApprovalInvalid("The approved summary does not match; reload and review it again.")
    a.decided_at = now
    if decision == "reject":
        a.status = "REJECTED"
        await brepo.add_event(
            db,
            journey.id,
            "APPROVAL_REJECTED",
            "user",
            saga_id=a.saga_id,
            payload={"approval_id": str(a.id), "kind": a.kind},
        )
        await due.apply_decline(db, journey, a, actor="user")
        await due.refresh_status(db, journey)
        await db.commit()
        return a
    if decision != "approve":
        raise ValidationFailed("decision must be approve or reject")
    a.status = "APPROVED"
    await brepo.add_event(
        db,
        journey.id,
        "APPROVAL_GRANTED",
        "user",
        saga_id=a.saga_id,
        payload={"approval_id": str(a.id), "kind": a.kind},
    )
    if a.kind == "CANCEL_CONFIRMED":
        await _free_saga_slot_for_cancel(db, journey)
        saga = await saga_mod.create(
            db, journey.id, "CANCEL", {"type": "cancel", "approval_id": str(a.id)}, now
        )
        a.saga_id = saga.id
        for i, x in enumerate(a.summary["legs"], start=1):
            leg = await db.get(JourneyLeg, uuid.UUID(x["leg_id"]))
            await steps_mod.leg_transition(
                db,
                journey,
                leg,
                E.CANCEL_APPROVED,
                "user",
                saga_id=saga.id,
                payload={"approval_id": str(a.id)},
            )
            key = saga_mod.step_key(
                journey.id, leg.id, "CANCEL_BOOKING", await _attempt_no(db, leg, "CANCEL_BOOKING")
            )
            saga_mod.add_step(
                db,
                saga,
                i,
                "CANCEL_BOOKING",
                leg.id,
                key,
                now,
                approval_id=a.id,
                is_compensation=True,
                max_attempts=4,
            )
    elif a.kind == "PRICE_INCREASE":
        leg = await db.get(JourneyLeg, uuid.UUID(a.summary["leg_id"]))
        from sqlalchemy import select

        step = (await db.execute(select(SagaStep).where(SagaStep.approval_id == a.id))).scalar_one()
        b = Booking(
            id=uuid.uuid4(),
            leg_id=leg.id,
            attempt_no=await brepo.next_attempt_no(db, leg.id),
            executor_provider_id=None,
            idempotency_key=step.idempotency_key,
            status="PROCESSING",
            amount_minor=a.summary["new_minor"] * journey.passengers,
            price_basis={
                **steps_mod.price_basis(leg, a.summary["new_minor"]),
                "approved_increase_pct": a.summary["pct"],
            },
            requested_at=now,
        )
        from app.providers.registry import get_registry

        ex = get_registry().for_booking(
            booking_mode=leg.booking_mode, offer_provider_id=leg.offer_provider_id, is_demo=journey.is_demo
        )
        b.executor_provider_id = ex.id if ex else None
        db.add(b)
        await db.flush()
        await steps_mod.leg_transition(
            db,
            journey,
            leg,
            E.PRICE_APPROVED,
            "user",
            saga_id=a.saga_id,
            step_id=step.id,
            booking_id=b.id,
            active_booking_id=b.id,
        )
        step.booking_id, step.status, step.next_attempt_at, step.updated_at = b.id, "PENDING", now, now
        saga = await db.get(SagaExecution, a.saga_id)
        await db.flush()
        await saga_mod.settle(db, saga, now)
    elif a.kind == "RECOVERY_PLAN":
        from app.services import recovery_service

        await recovery_service.on_plan_approved(db, journey, a)
    await due.refresh_status(db, journey)
    await db.commit()
    from app.booking import runner

    runner.kick()
    return a
