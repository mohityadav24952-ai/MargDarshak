"""Leg booking state machine (§6.2): the only place transitions are defined. No I/O.

`transition(state, event)` returns the next state or raises IllegalTransitionError. Callers persist the
change with an optimistic-lock update and write booking_events in the same transaction.
Journey status is derived (`derive_journey_status`), never set directly.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.domain.enums import LegStatus as S


class LegEvent(StrEnum):
    TRAVELLERS_MISSING = "TRAVELLERS_MISSING"
    INFO_COMPLETE = "INFO_COMPLETE"
    BOOK_REQUESTED = "BOOK_REQUESTED"  # the click is the consent
    PRICE_INCREASED = "PRICE_INCREASED"  # re-quote > 5 %
    PRICE_APPROVED = "PRICE_APPROVED"
    PRICE_DECLINED = "PRICE_DECLINED"  # rejected or expired
    HANDOFF_STARTED = "HANDOFF_STARTED"
    HANDOFF_OPENED = "HANDOFF_OPENED"
    SUPPLIER_CONFIRMED = "SUPPLIER_CONFIRMED"
    SUPPLIER_REJECTED = "SUPPLIER_REJECTED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    STATUS_CONFIRMED = "STATUS_CONFIRMED"
    USER_REPORTED_CONFIRMED = "USER_REPORTED_CONFIRMED"
    STATUS_NOT_BOOKED = "STATUS_NOT_BOOKED"
    RETRY = "RETRY"
    DISRUPTED = "DISRUPTED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCEL_APPROVED = "CANCEL_APPROVED"
    CANCEL_DECLINED_TO_CONFIRMED = "CANCEL_DECLINED_TO_CONFIRMED"
    CANCEL_DECLINED_TO_DISRUPTED = "CANCEL_DECLINED_TO_DISRUPTED"
    CANCEL_CONFIRMED = "CANCEL_CONFIRMED"
    CANCEL_EXHAUSTED = "CANCEL_EXHAUSTED"
    CANCEL_RETRY = "CANCEL_RETRY"
    REPLACED = "REPLACED"


E = LegEvent

TRANSITIONS: dict[tuple[S, LegEvent], S] = {
    (S.NOT_STARTED, E.TRAVELLERS_MISSING): S.AWAITING_INFO,
    (S.AWAITING_INFO, E.INFO_COMPLETE): S.NOT_STARTED,
    (S.NOT_STARTED, E.BOOK_REQUESTED): S.PROCESSING,
    (S.NOT_STARTED, E.PRICE_INCREASED): S.AWAITING_APPROVAL,
    (S.AWAITING_APPROVAL, E.PRICE_APPROVED): S.PROCESSING,
    (S.AWAITING_APPROVAL, E.PRICE_DECLINED): S.NOT_STARTED,
    (S.NOT_STARTED, E.HANDOFF_STARTED): S.HANDOFF_REQUIRED,
    (S.HANDOFF_REQUIRED, E.HANDOFF_OPENED): S.AWAITING_EXTERNAL_CONFIRMATION,
    (S.PROCESSING, E.SUPPLIER_CONFIRMED): S.CONFIRMED,
    (S.PROCESSING, E.SUPPLIER_REJECTED): S.FAILED,
    (S.PROCESSING, E.OUTCOME_UNKNOWN): S.AWAITING_EXTERNAL_CONFIRMATION,
    (S.AWAITING_EXTERNAL_CONFIRMATION, E.STATUS_CONFIRMED): S.CONFIRMED,
    (S.AWAITING_EXTERNAL_CONFIRMATION, E.USER_REPORTED_CONFIRMED): S.CONFIRMED,
    (S.AWAITING_EXTERNAL_CONFIRMATION, E.STATUS_NOT_BOOKED): S.FAILED,
    (S.FAILED, E.RETRY): S.NOT_STARTED,
    (S.CONFIRMED, E.DISRUPTED): S.DISRUPTED,
    (S.CONFIRMED, E.CANCEL_REQUESTED): S.CANCELLATION_PENDING_APPROVAL,
    (S.DISRUPTED, E.CANCEL_REQUESTED): S.CANCELLATION_PENDING_APPROVAL,
    (S.CANCELLATION_PENDING_APPROVAL, E.CANCEL_APPROVED): S.CANCELLING,
    (S.CANCELLATION_PENDING_APPROVAL, E.CANCEL_DECLINED_TO_CONFIRMED): S.CONFIRMED,
    (S.CANCELLATION_PENDING_APPROVAL, E.CANCEL_DECLINED_TO_DISRUPTED): S.DISRUPTED,
    (S.CANCELLING, E.CANCEL_CONFIRMED): S.CANCELLED,
    (S.CANCELLING, E.CANCEL_EXHAUSTED): S.CANCEL_FAILED,
    (S.CANCEL_FAILED, E.CANCEL_RETRY): S.CANCELLING,
    (S.FAILED, E.REPLACED): S.REPLACED,
    (S.DISRUPTED, E.REPLACED): S.REPLACED,
    (S.CANCELLED, E.REPLACED): S.REPLACED,
}

TERMINAL = {S.REPLACED}
BOOKED = {S.CONFIRMED}
SETTLED_FOR_TRAVEL = {S.CONFIRMED}
IN_FLIGHT = {S.PROCESSING, S.AWAITING_EXTERNAL_CONFIRMATION, S.CANCELLING, S.AWAITING_APPROVAL}


class IllegalTransitionError(Exception):
    def __init__(self, state: S, event: LegEvent):
        super().__init__(f"{state} --{event}--> not allowed")
        self.state, self.event = state, event


def transition(state: S | str, event: LegEvent | str) -> S:
    key = (S(state), LegEvent(event))
    if key not in TRANSITIONS:
        raise IllegalTransitionError(*key)
    return TRANSITIONS[key]


def can(state: S | str, event: LegEvent | str) -> bool:
    return (S(state), LegEvent(event)) in TRANSITIONS


def cancel_declined_event(prior_status: S | str) -> LegEvent:
    """A rejected/expired cancellation approval returns the leg to its stored prior status (§6.2)."""
    return (
        E.CANCEL_DECLINED_TO_DISRUPTED if S(prior_status) == S.DISRUPTED else E.CANCEL_DECLINED_TO_CONFIRMED
    )


class JourneyStatus(StrEnum):
    PLANNED = "PLANNED"
    BOOKING_IN_PROGRESS = "BOOKING_IN_PROGRESS"
    PARTIALLY_BOOKED = "PARTIALLY_BOOKED"
    FULLY_BOOKED = "FULLY_BOOKED"
    AT_RISK = "AT_RISK"
    RECOVERING = "RECOVERING"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class LegView:
    id: str
    status: S
    arrive_at: datetime | None = None


def derive_journey_status(
    legs: Iterable[LegView],
    dependencies: Iterable[tuple[str, str]] = (),
    open_case: bool = False,
    now: datetime | None = None,
) -> JourneyStatus:
    """§6.2: derived from active legs, dependencies (upstream, downstream) and an open recovery case."""
    legs = [x for x in legs if x.status not in TERMINAL]
    if not legs:
        return JourneyStatus.CANCELLED
    if open_case:
        return JourneyStatus.RECOVERING
    st = {x.id: x.status for x in legs}
    deps = list(dependencies)
    for x in legs:
        if x.status in (S.DISRUPTED, S.FAILED):
            linked = {d for u, d in deps if u == x.id} | {u for u, d in deps if d == x.id}
            if any(st.get(other) == S.CONFIRMED for other in linked):
                return JourneyStatus.AT_RISK
    statuses = set(st.values())
    if statuses <= {S.CANCELLED}:
        return JourneyStatus.CANCELLED
    if statuses <= {S.CONFIRMED, S.CANCELLED} and S.CONFIRMED in statuses:
        last = max((x.arrive_at for x in legs if x.arrive_at), default=None)
        if now and last and now > last:
            return JourneyStatus.COMPLETED
        return JourneyStatus.FULLY_BOOKED
    if statuses & IN_FLIGHT:
        return JourneyStatus.BOOKING_IN_PROGRESS
    if S.CONFIRMED in statuses:
        return JourneyStatus.PARTIALLY_BOOKED
    return JourneyStatus.PLANNED
