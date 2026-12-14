"""Saga step execution (§6.3–6.5). Persist before execute: every phase is its own short transaction and the
adapter call happens between them, never inside an open transaction.

BOOK_LEG:     prepare (re-quote → price approval, or NOT_STARTED → PROCESSING + bookings row) → book() →
              apply result. Timeout/5xx → UNKNOWN → RECONCILING (never a blind retry).
RECONCILE:    get_status(step key) with backoff 2 s, 5 s, 15 s → SUCCEEDED / FAILED / NEEDS_ATTENTION.
CANCEL_BOOKING: approval re-read + hash recomputed → cancel() → retries 3 → CANCEL_FAILED.
"""

from __future__ import annotations

import random
import uuid
from datetime import timedelta
from typing import Any

import structlog

from app import clock
from app.booking import approvals as appr
from app.booking import saga as saga_mod
from app.db_models import Approval, Booking, Journey, JourneyLeg, SagaExecution, SagaStep
from app.domain.enums import LegStatus as S
from app.domain.state_machine import LegEvent as E
from app.domain.state_machine import cancel_declined_event, transition
from app.providers.base import (
    BookRequest,
    BookResult,
    CancelRequest,
    DemoIsolationError,
    ProviderRateLimited,
    ProviderServerError,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo

log = structlog.get_logger()

RECONCILE_BACKOFF = (2, 5, 15)
PRE_SEND_BACKOFF = (5, 20)  # 429 / connection error before the request was sent: retry 2 with the same key
CANCEL_BACKOFF = (2, 5, 15)
JITTER = 0.2


def backoff(seconds: int, jitter: float = JITTER) -> timedelta:
    return timedelta(seconds=seconds * (1 + random.uniform(0, jitter)))


def _session_scope():
    from app.db import session_scope

    return session_scope()


async def leg_transition(
    db,
    journey: Journey,
    leg: JourneyLeg,
    event: E,
    actor: str,
    *,
    saga_id=None,
    step_id=None,
    booking_id=None,
    payload: dict | None = None,
    **values,
) -> str:
    """State-machine transition + optimistic-lock update + booking_events row, one transaction (§6.2)."""
    frm = leg.status
    to = transition(frm, event)
    ok = await jrepo.set_leg_status(db, leg.id, leg.version, str(to), **values)
    if not ok:
        from app.errors import LegNotBookable

        raise LegNotBookable("The leg changed in another tab; reload and try again.")
    await db.refresh(leg)
    await brepo.add_event(
        db,
        journey.id,
        str(event),
        actor,
        leg_id=leg.id,
        booking_id=booking_id,
        saga_id=saga_id,
        saga_step_id=step_id,
        from_status=frm,
        to_status=str(to),
        payload=payload or {},
    )
    return str(to)


def price_basis(leg: JourneyLeg, quoted_minor: int | None) -> dict[str, Any]:
    prov = (leg.provenance or {}).get("price") or {}
    return {
        "offer_price_min_minor": leg.price_min_minor,
        "offer_price_max_minor": leg.price_max_minor,
        "price_provenance": prov.get("label"),
        "price_fetched_at": prov.get("fetched_at"),
        "quoted_minor": quoted_minor,
    }


def book_request(step: SagaStep, journey: Journey, leg: JourneyLeg) -> BookRequest:
    return BookRequest(
        idempotency_key=step.idempotency_key,
        client_reference=str(leg.id),
        journey_id=str(journey.id),
        leg_seq=leg.seq,
        offer=leg.offer_snapshot,
        passengers=journey.passengers,
        is_demo=journey.is_demo and leg.is_demo,
    )


async def _load(db, step_id: uuid.UUID):
    step = await db.get(SagaStep, step_id)
    saga = await db.get(SagaExecution, step.saga_id)
    leg = await db.get(JourneyLeg, step.leg_id) if step.leg_id else None
    journey = await db.get(Journey, saga.journey_id)
    return step, saga, leg, journey


async def execute(step_id: uuid.UUID, registry) -> None:
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        action, status = step.action, step.status
    try:
        if action == "BOOK_LEG" and status in ("RECONCILING", "UNKNOWN"):
            await _reconcile(step_id, registry)
        elif action == "BOOK_LEG":
            await _book(step_id, registry)
        elif action == "CANCEL_BOOKING":
            await _cancel(step_id, registry)
        elif action == "RECONCILE_STATUS":
            await _reconcile(step_id, registry)
        else:
            async with _session_scope() as db:
                step = await db.get(SagaStep, step_id)
                step.status, step.error = "FAILED", {"reason": f"unsupported action {action}"}
    finally:
        async with _session_scope() as db:
            step, saga, leg, journey = await _load(db, step_id)
            step.lease_until = None
            await db.flush()
            await saga_mod.settle(db, saga, clock.now())
            from app.services import due, recovery_service

            await db.flush()
            await recovery_service.maybe_resolve(db, journey)
            await due.refresh_status(db, journey)


def _executor(registry, journey: Journey, leg: JourneyLeg):
    return registry.for_booking(
        booking_mode=leg.booking_mode, offer_provider_id=leg.offer_provider_id, is_demo=journey.is_demo
    )


# ------------------------------------------------------------------ BOOK_LEG


async def _book(step_id, registry) -> None:
    now = clock.now()
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        replaces = (step.result or {}).get("replaces_leg_id")
        if replaces and not leg.is_active:
            from app.services import recovery_service

            if not await recovery_service.activate_replacement(db, journey, leg, uuid.UUID(replaces)):
                step.status, step.error, step.updated_at = (
                    "NEEDS_ATTENTION",
                    {"reason": "old leg still booked"},
                    now,
                )
                return
            await db.refresh(leg)
        leg_status, has_booking = leg.status, step.booking_id is not None
        if leg_status == S.NOT_STARTED and step.status == "PENDING":
            needs_prepare = True
        elif leg_status == S.PROCESSING and has_booking:
            needs_prepare = False
        else:  # the leg moved on (another tab, recovery): nothing to do
            step.status, step.error, step.updated_at = "SKIPPED", {"reason": f"leg is {leg_status}"}, now
            return
        executor = _executor(registry, journey, leg)
        if executor is None:  # handoff leg: the user books on the supplier site and reports the reference
            await leg_transition(
                db,
                journey,
                leg,
                E.HANDOFF_STARTED,
                "system",
                saga_id=saga.id,
                step_id=step.id,
                payload={"handoff_url": leg.handoff_url},
            )
            step.status, step.updated_at = "NEEDS_ATTENTION", now
            step.result = {
                **(step.result or {}),
                "handoff": True,
                "handoff_url": leg.handoff_url,
                "instruction": "Book on the supplier site, then report the reference.",
            }
            return
        req = book_request(step, journey, leg)

    quoted = None
    if needs_prepare and hasattr(executor, "requote") and leg.price_min_minor is not None:
        try:
            quoted = (await executor.requote(req)).price.min_minor
        except DemoIsolationError:
            raise
        except Exception as e:  # noqa: BLE001 — a failed re-quote books at the offer price shown
            log.warning("requote_failed", error=type(e).__name__)

    if needs_prepare:
        async with _session_scope() as db:
            step, saga, leg, journey = await _load(db, step_id)
            pct = appr.price_increase(leg.price_min_minor, quoted)
            if pct is not None:
                summary = {
                    "kind": "PRICE_INCREASE",
                    "journey_id": str(journey.id),
                    "leg_id": str(leg.id),
                    "leg_seq": leg.seq,
                    "old_minor": leg.price_min_minor,
                    "new_minor": quoted,
                    "pct": round(pct * 100, 1),
                    "passengers": journey.passengers,
                    "step_id": str(step.id),
                }
                a = appr.new_approval(journey.id, "PRICE_INCREASE", summary, clock.now(), saga_id=saga.id)
                db.add(a)
                await db.flush()
                await leg_transition(
                    db,
                    journey,
                    leg,
                    E.PRICE_INCREASED,
                    "supplier",
                    saga_id=saga.id,
                    step_id=step.id,
                    payload={"old_minor": leg.price_min_minor, "new_minor": quoted, "approval_id": str(a.id)},
                )
                step.status, step.approval_id, step.updated_at = "WAITING_APPROVAL", a.id, clock.now()
                brepo.notify(
                    db,
                    session_id=journey.session_id,
                    journey_id=journey.id,
                    kind="PRICE_INCREASE",
                    severity="warning",
                    title=f"Leg {leg.seq}: price went up {round(pct * 100)}%",
                    body="Approve the new price to continue booking, or decline to keep the leg unbooked.",
                    is_demo=journey.is_demo,
                )
                return
            booking = Booking(
                id=uuid.uuid4(),
                leg_id=leg.id,
                attempt_no=await brepo.next_attempt_no(db, leg.id),
                executor_provider_id=executor.id,
                idempotency_key=step.idempotency_key,
                status="PROCESSING",
                amount_minor=(quoted or leg.price_min_minor or 0) * journey.passengers
                if (quoted or leg.price_min_minor)
                else None,
                price_basis=price_basis(leg, quoted),
                requested_at=clock.now(),
            )
            db.add(booking)
            await db.flush()
            await leg_transition(
                db,
                journey,
                leg,
                E.BOOK_REQUESTED,
                "system",
                saga_id=saga.id,
                step_id=step.id,
                booking_id=booking.id,
                payload={"executor": executor.id},
                active_booking_id=booking.id,
            )
            step.booking_id = booking.id
            step.status, step.attempts, step.updated_at = "RUNNING", step.attempts + 1, clock.now()
            await brepo.add_event(
                db,
                journey.id,
                "BOOK_CALL_STARTED",
                "system",
                leg_id=leg.id,
                booking_id=booking.id,
                saga_id=saga.id,
                saga_step_id=step.id,
            )
    else:
        async with _session_scope() as db:
            step = await db.get(SagaStep, step_id)
            step.status, step.attempts, step.updated_at = "RUNNING", step.attempts + 1, clock.now()

    try:
        result = await executor.book(req)
    except (ProviderTimeout, ProviderServerError) as e:
        await _to_reconcile(step_id, e)
        return
    except (ProviderRateLimited, ProviderUnavailable) as e:
        await _pre_send_retry(step_id, e)
        return
    except Exception as e:  # noqa: BLE001 — unknown error after a possible send: reconcile, never retry blindly
        await _to_reconcile(step_id, e)
        return
    await _apply_book_result(step_id, result, source_from=executor)


async def _to_reconcile(step_id, e: Exception) -> None:
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        step.status = "RECONCILING"
        step.result = {"reconcile_attempts": 0}
        step.error = {"type": type(e).__name__, "message": str(e)[:200]}
        step.next_attempt_at = clock.now() + backoff(RECONCILE_BACKOFF[0])
        if step.booking_id:
            b = await db.get(Booking, step.booking_id)
            b.status, b.last_error = "UNKNOWN", step.error
        await brepo.add_event(
            db,
            journey.id,
            "BOOK_OUTCOME_UNKNOWN",
            "system",
            leg_id=leg.id,
            booking_id=step.booking_id,
            saga_id=saga.id,
            saga_step_id=step.id,
            payload={"error": type(e).__name__},
        )


async def _pre_send_retry(step_id, e: Exception) -> None:
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        retries_done = step.attempts - 1
        if retries_done < len(PRE_SEND_BACKOFF):
            step.status = "PENDING"
            step.next_attempt_at = clock.now() + backoff(PRE_SEND_BACKOFF[retries_done])
            step.error = {"type": type(e).__name__, "retry": retries_done + 1}
            return
    await _apply_book_result(
        step_id, BookResult(status="REJECTED", reason="PROVIDER_UNAVAILABLE"), source_from=None
    )


def _confirmation_source(executor) -> str:
    if executor is None or getattr(executor, "is_simulated", False):
        return "SIMULATED"
    return "SANDBOX" if "sandbox" in getattr(executor, "id", "") else "SUPPLIER"


async def _apply_book_result(step_id, result: BookResult, source_from) -> None:
    now = clock.now()
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        booking = await db.get(Booking, step.booking_id) if step.booking_id else None
        if result.status == "CONFIRMED":
            if leg.status == S.CONFIRMED:
                same = booking is not None and booking.supplier_ref == result.supplier_ref
                await brepo.add_event(
                    db,
                    journey.id,
                    "DUPLICATE_CONFIRMATION_IGNORED" if same else "CONFLICTING_CONFIRMATION",
                    "supplier",
                    leg_id=leg.id,
                    booking_id=step.booking_id,
                    saga_id=saga.id,
                    saga_step_id=step.id,
                    payload={"supplier_ref": result.supplier_ref},
                )
                step.status = "SUCCEEDED" if same else "NEEDS_ATTENTION"
                step.updated_at = now
                return
            booking.status = "CONFIRMED"
            booking.confirmation_source = _confirmation_source(source_from)
            booking.supplier_ref = result.supplier_ref
            booking.amount_minor = (
                result.amount_minor if result.amount_minor is not None else booking.amount_minor
            )
            booking.fare_rules = result.fare_rules or {}
            booking.confirmed_at = now
            booking.version += 1
            event = E.SUPPLIER_CONFIRMED if leg.status == S.PROCESSING else E.STATUS_CONFIRMED
            await leg_transition(
                db,
                journey,
                leg,
                event,
                "simulator" if booking.confirmation_source == "SIMULATED" else "supplier",
                saga_id=saga.id,
                step_id=step.id,
                booking_id=booking.id,
                payload={
                    "supplier_ref": result.supplier_ref,
                    "confirmation_source": booking.confirmation_source,
                },
                active_booking_id=booking.id,
            )
            if result.duplicate:
                await brepo.add_event(
                    db,
                    journey.id,
                    "DUPLICATE_CONFIRMATION_IGNORED",
                    "supplier",
                    leg_id=leg.id,
                    booking_id=booking.id,
                    saga_id=saga.id,
                    saga_step_id=step.id,
                    payload={"supplier_ref": result.supplier_ref},
                )
            step.status, step.result, step.updated_at = (
                "SUCCEEDED",
                {"supplier_ref": result.supplier_ref},
                now,
            )
            demo = booking.confirmation_source == "SIMULATED"
            brepo.notify(
                db,
                session_id=journey.session_id,
                journey_id=journey.id,
                kind="LEG_CONFIRMED",
                severity="info",
                title=f"Leg {leg.seq} confirmed" + (" (demo booking, no ticket issued)" if demo else ""),
                body=f"Reference {result.supplier_ref}.",
                is_demo=journey.is_demo,
            )
            return
        # definitive rejection / not booked
        if booking:
            booking.status, booking.last_error, booking.version = (
                "FAILED",
                {"reason": result.reason},
                booking.version + 1,
            )
        event = E.SUPPLIER_REJECTED if leg.status == S.PROCESSING else E.STATUS_NOT_BOOKED
        await leg_transition(
            db,
            journey,
            leg,
            event,
            "supplier",
            saga_id=saga.id,
            step_id=step.id,
            booking_id=step.booking_id,
            payload={"reason": result.reason},
        )
        step.status, step.error, step.updated_at = "FAILED", {"reason": result.reason}, now
        brepo.notify(
            db,
            session_id=journey.session_id,
            journey_id=journey.id,
            kind="LEG_FAILED",
            severity="critical",
            title=f"Leg {leg.seq} could not be booked ({result.reason})",
            body="Your other bookings are unchanged. Open the journey to see recovery options.",
            is_demo=journey.is_demo,
        )
        # Same transaction as the failure: a reader never sees a FAILED leg without its recovery case
        # (otherwise the journey briefly derives as PLANNED; D-022).
        from app.services import due

        await due.on_leg_failed(db, journey, leg_id=leg.id)


# ------------------------------------------------------------------ RECONCILE


async def _reconcile(step_id, registry) -> None:
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        executor = _executor(registry, journey, leg)
        booking = await db.get(Booking, step.booking_id) if step.booking_id else None
        key, ref = step.idempotency_key, booking.supplier_ref if booking else None
        step.status = "RECONCILING"
    try:
        result = await executor.get_status(key, ref)
    except Exception as e:  # noqa: BLE001
        async with _session_scope() as db:
            step, saga, leg, journey = await _load(db, step_id)
            n = int((step.result or {}).get("reconcile_attempts", 0)) + 1
            step.result = {**(step.result or {}), "reconcile_attempts": n}
            step.error = {"type": type(e).__name__}
            if n < len(RECONCILE_BACKOFF):
                step.next_attempt_at = clock.now() + backoff(RECONCILE_BACKOFF[n])
                return
            step.status = "NEEDS_ATTENTION"
            if booking := (await db.get(Booking, step.booking_id) if step.booking_id else None):
                booking.status = "AWAITING_EXTERNAL_CONFIRMATION"
            await leg_transition(
                db,
                journey,
                leg,
                E.OUTCOME_UNKNOWN,
                "system",
                saga_id=saga.id,
                step_id=step.id,
                booking_id=step.booking_id,
                payload={"reason": "status check inconclusive"},
            )
            brepo.notify(
                db,
                session_id=journey.session_id,
                journey_id=journey.id,
                kind="OUTCOME_UNKNOWN",
                severity="warning",
                title=f"Leg {leg.seq}: booking outcome unknown",
                body="We could not confirm the result. Check with the supplier and report the reference.",
                is_demo=journey.is_demo,
            )
        return
    if result.status == "NOT_FOUND":
        result = BookResult(status="REJECTED", reason="NOT_BOOKED")
    await _apply_book_result(step_id, result, source_from=executor)


# ------------------------------------------------------------------ CANCEL_BOOKING


async def _cancel(step_id, registry) -> None:
    now = clock.now()
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        approval = await db.get(Approval, step.approval_id) if step.approval_id else None
        if step.approval_id and not appr.valid_for_execution(approval, now):
            step.status, step.error, step.updated_at = (
                "SKIPPED",
                {"reason": "approval invalid or changed"},
                now,
            )
            prior = _prior_status(approval, leg.id)
            if leg.status == S.CANCELLING:
                # CANCELLING has no direct way back; the approval is void, so the cancel is abandoned → CANCEL_FAILED
                await leg_transition(
                    db,
                    journey,
                    leg,
                    E.CANCEL_EXHAUSTED,
                    "system",
                    saga_id=saga.id,
                    step_id=step.id,
                    payload={"reason": "approval invalid", "prior": prior},
                )
            return
        if leg.status != S.CANCELLING:
            step.status, step.error, step.updated_at = "SKIPPED", {"reason": f"leg is {leg.status}"}, now
            return
        executor = _executor(registry, journey, leg)
        booking = await db.get(Booking, leg.active_booking_id) if leg.active_booking_id else None
        if executor is None or booking is None or booking.executor_provider_id is None:
            step.status, step.updated_at = (
                "NEEDS_ATTENTION",
                now,
            )  # handoff: user cancels on the site, reports outcome
            step.result = {
                "handoff_url": leg.handoff_url,
                "instruction": "Cancel on the supplier site, then report the outcome.",
            }
            return
        booking.status = "CANCELLING"
        step.booking_id = booking.id
        step.status, step.attempts, step.updated_at = "RUNNING", step.attempts + 1, now
        req = CancelRequest(
            idempotency_key=step.idempotency_key,
            client_reference=str(leg.id),
            journey_id=str(journey.id),
            leg_seq=leg.seq,
            supplier_ref=booking.supplier_ref,
            is_demo=journey.is_demo,
        )
    try:
        res = await executor.cancel(req)
        status = res.status
    except Exception as e:  # noqa: BLE001 — cancel is idempotent by key: retry
        res, status = None, f"ERROR:{type(e).__name__}"
    async with _session_scope() as db:
        step, saga, leg, journey = await _load(db, step_id)
        booking = await db.get(Booking, step.booking_id)
        if status == "CANCELLED":
            booking.status, booking.cancelled_at, booking.version = (
                "CANCELLED",
                clock.now(),
                booking.version + 1,
            )
            await leg_transition(
                db,
                journey,
                leg,
                E.CANCEL_CONFIRMED,
                "simulator" if journey.is_demo else "supplier",
                saga_id=saga.id,
                step_id=step.id,
                booking_id=booking.id,
                payload={"refund_minor": res.refund_minor, "fee_minor": res.fee_minor},
            )
            step.status, step.result, step.updated_at = (
                "SUCCEEDED",
                {"refund_minor": res.refund_minor, "fee_minor": res.fee_minor},
                clock.now(),
            )
            return
        if status == "NOT_FOUND":
            step.status, step.error = "NEEDS_ATTENTION", {"reason": "supplier has no such booking"}
            return
        if step.attempts <= len(CANCEL_BACKOFF):
            step.status = "PENDING"
            step.error = {"reason": status}
            step.next_attempt_at = clock.now() + backoff(CANCEL_BACKOFF[step.attempts - 1])
            return
        booking.status = "CANCEL_FAILED"
        await leg_transition(
            db,
            journey,
            leg,
            E.CANCEL_EXHAUSTED,
            "system",
            saga_id=saga.id,
            step_id=step.id,
            booking_id=booking.id,
            payload={"reason": status},
        )
        step.status, step.error = "FAILED", {"reason": status}
        brepo.notify(
            db,
            session_id=journey.session_id,
            journey_id=journey.id,
            kind="CANCEL_FAILED",
            severity="critical",
            title=f"Leg {leg.seq}: cancellation failed",
            body="Nothing was double-booked. Retry the cancellation.",
            is_demo=journey.is_demo,
        )


def _prior_status(approval: Approval | None, leg_id) -> str:
    for x in ((approval.summary if approval else {}) or {}).get("legs", []):
        if x.get("leg_id") == str(leg_id):
            return x.get("prior_status", "CONFIRMED")
    return "CONFIRMED"


async def decline_cancellation(db, journey: Journey, leg: JourneyLeg, approval: Approval, actor: str) -> None:
    """Rejected/expired cancellation approval → leg back to its stored prior status (§6.2)."""
    if leg.status == S.CANCELLATION_PENDING_APPROVAL:
        await leg_transition(
            db,
            journey,
            leg,
            cancel_declined_event(_prior_status(approval, leg.id)),
            actor,
            payload={"approval_id": str(approval.id), "decision": approval.status},
        )
