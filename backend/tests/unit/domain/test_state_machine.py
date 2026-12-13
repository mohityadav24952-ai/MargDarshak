"""§13.3 state machine: every table row allowed, everything else IllegalTransition; derived journey status."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.enums import LegStatus as S
from app.domain.state_machine import (
    TRANSITIONS,
    IllegalTransitionError,
    JourneyStatus,
    LegEvent,
    LegView,
    cancel_declined_event,
    derive_journey_status,
    transition,
)


@pytest.mark.parametrize(("key", "to"), list(TRANSITIONS.items()))
def test_allowed(key, to):
    assert transition(*key) == to


def test_everything_else_illegal():
    allowed = set(TRANSITIONS)
    for s in S:
        for e in LegEvent:
            if (s, e) not in allowed:
                with pytest.raises(IllegalTransitionError):
                    transition(s, e)


def test_key_paths():
    assert transition(S.PROCESSING, LegEvent.OUTCOME_UNKNOWN) == S.AWAITING_EXTERNAL_CONFIRMATION
    with pytest.raises(IllegalTransitionError):
        transition(S.CONFIRMED, LegEvent.CANCEL_APPROVED)  # cancelling a confirmed leg needs approval first
    with pytest.raises(IllegalTransitionError):
        transition(S.REPLACED, LegEvent.RETRY)
    assert transition(S.CANCELLATION_PENDING_APPROVAL, cancel_declined_event(S.DISRUPTED)) == S.DISRUPTED
    assert transition(S.CANCELLATION_PENDING_APPROVAL, cancel_declined_event(S.CONFIRMED)) == S.CONFIRMED


def test_derived_status():
    now = datetime(2027, 1, 15, tzinfo=UTC)
    L = lambda i, s, arr=None: LegView(i, s, arr)  # noqa: E731
    assert derive_journey_status([L("a", S.NOT_STARTED), L("b", S.NOT_STARTED)]) == JourneyStatus.PLANNED
    assert (
        derive_journey_status([L("a", S.PROCESSING), L("b", S.NOT_STARTED)])
        == JourneyStatus.BOOKING_IN_PROGRESS
    )
    assert (
        derive_journey_status([L("a", S.CONFIRMED), L("b", S.NOT_STARTED)]) == JourneyStatus.PARTIALLY_BOOKED
    )
    assert derive_journey_status([L("a", S.CONFIRMED), L("b", S.CONFIRMED)]) == JourneyStatus.FULLY_BOOKED
    deps = [("a", "b")]
    assert derive_journey_status([L("a", S.FAILED), L("b", S.CONFIRMED)], deps) == JourneyStatus.AT_RISK
    assert derive_journey_status([L("a", S.FAILED), L("b", S.NOT_STARTED)], deps) == JourneyStatus.PLANNED
    assert (
        derive_journey_status([L("a", S.DISRUPTED), L("b", S.CONFIRMED)], deps, open_case=True)
        == JourneyStatus.RECOVERING
    )
    past = now - timedelta(hours=1)
    assert derive_journey_status([L("a", S.CONFIRMED, past)], now=now) == JourneyStatus.COMPLETED
    assert derive_journey_status([L("a", S.CANCELLED)]) == JourneyStatus.CANCELLED
    assert derive_journey_status([L("a", S.REPLACED)]) == JourneyStatus.CANCELLED
