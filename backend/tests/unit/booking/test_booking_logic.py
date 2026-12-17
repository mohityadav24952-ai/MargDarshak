"""Pure booking logic (no DB): approval hashing/expiry, Saga status, step keys, dependencies, demo booking
modes, anchored search feasibility, recovery explanation, fees from fare rules."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest

from app.booking import approvals as appr
from app.booking import dependencies as deps
from app.booking import saga as saga_mod
from app.booking.steps import backoff
from app.domain.enums import Mode, RiskLevel
from app.route_engine import anchored
from app.route_engine.engine import RefData
from app.route_engine.timetable import IST
from app.services.journey_service import booking_mode_for, leg_actions
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import D, registry

NOW = datetime(2027, 1, 10, 9, 0, tzinfo=IST)


# ------------------------------------------------------------------ approvals


def test_payload_hash_is_canonical_and_order_independent():
    a = {"legs": [{"leg_id": "x", "fee_minor": 100}], "kind": "CANCEL_CONFIRMED"}
    b = {"kind": "CANCEL_CONFIRMED", "legs": [{"fee_minor": 100, "leg_id": "x"}]}
    assert appr.payload_hash(a) == appr.payload_hash(b)
    c = {"kind": "CANCEL_CONFIRMED", "legs": [{"fee_minor": 101, "leg_id": "x"}]}
    assert appr.payload_hash(a) != appr.payload_hash(c)


def test_approval_expiry_is_lazy_and_hash_checked():
    a = appr.new_approval(uuid.uuid4(), "CANCEL_CONFIRMED", {"legs": []}, NOW)
    assert a.status == "PENDING" and a.expires_at == NOW + timedelta(minutes=30)
    assert not appr.is_expired(a, NOW + timedelta(minutes=29))
    assert appr.is_expired(a, NOW + timedelta(minutes=30))
    assert not appr.valid_for_execution(a, NOW)  # not approved yet
    a.status = "APPROVED"
    assert appr.valid_for_execution(a, NOW)
    a.summary = {"legs": [{"leg_id": "tampered"}]}  # stored summary changed after approval
    assert not appr.valid_for_execution(a, NOW)


def test_price_increase_threshold_is_strictly_above_5_percent():
    assert appr.price_increase(10000, 10500) is None
    assert appr.price_increase(10000, 10501) == pytest.approx(0.0501)
    assert appr.price_increase(None, 20000) is None
    assert appr.price_increase(10000, 9000) is None


# ------------------------------------------------------------------ saga


def test_step_key_is_deterministic_and_per_attempt():
    j, leg = uuid.uuid4(), uuid.uuid4()
    k1 = saga_mod.step_key(j, leg, "BOOK_LEG", 1)
    assert k1 == saga_mod.step_key(j, leg, "BOOK_LEG", 1)
    assert k1 != saga_mod.step_key(j, leg, "BOOK_LEG", 2)
    assert k1 != saga_mod.step_key(j, leg, "CANCEL_BOOKING", 1)
    assert len(k1) == 64


@pytest.mark.parametrize(
    "kind,steps,expected",
    [
        ("BOOK", [("BOOK_LEG", "SUCCEEDED"), ("BOOK_LEG", "PENDING")], "RUNNING"),
        ("BOOK", [("BOOK_LEG", "SUCCEEDED"), ("BOOK_LEG", "SUCCEEDED")], "COMPLETED"),
        ("BOOK", [("BOOK_LEG", "FAILED"), ("BOOK_LEG", "PENDING")], "RECOVERY_NEEDED"),
        ("BOOK", [("BOOK_LEG", "WAITING_APPROVAL"), ("BOOK_LEG", "PENDING")], "PAUSED"),
        ("BOOK", [("BOOK_LEG", "RECONCILING")], "RUNNING"),
        # CANCEL_FAIL in a recovery: pause, the replacement booking behind it stays PENDING (no paying twice)
        ("RECOVERY", [("CANCEL_BOOKING", "FAILED"), ("BOOK_LEG", "PENDING")], "PAUSED"),
        ("RECOVERY", [("CANCEL_BOOKING", "SUCCEEDED"), ("BOOK_LEG", "PENDING")], "RUNNING"),
        ("CANCEL", [("CANCEL_BOOKING", "FAILED")], "PAUSED"),
        ("CANCEL", [("CANCEL_BOOKING", "SUCCEEDED")], "COMPLETED"),
    ],
)
def test_saga_status(kind, steps, expected):
    assert saga_mod.status_for(kind, steps) == expected


def test_handoff_steps_do_not_block_the_saga():
    steps = [("BOOK_LEG", "NEEDS_ATTENTION", True), ("BOOK_LEG", "PENDING", False)]
    assert saga_mod.status_for("BOOK", steps) == "RUNNING"
    assert saga_mod.status_for("BOOK", [("BOOK_LEG", "NEEDS_ATTENTION", True)]) == "COMPLETED"
    # a non-handoff step needing attention (outcome unknown) pauses
    assert (
        saga_mod.status_for("BOOK", [("BOOK_LEG", "NEEDS_ATTENTION", False), ("BOOK_LEG", "PENDING", False)])
        == "PAUSED"
    )


def test_scarcity_order_books_flights_first():
    modes = ["BUS", "TRAIN", "FLIGHT", "HOTEL"]
    assert sorted(modes, key=lambda m: saga_mod.SCARCITY[m]) == ["FLIGHT", "HOTEL", "TRAIN", "BUS"]


def test_backoff_has_bounded_jitter():
    for _ in range(50):
        b = backoff(5).total_seconds()
        assert 5 <= b <= 6


# ------------------------------------------------------------------ journeys


def test_demo_booking_modes_and_live_handoff():
    flight = {"offer_provider_id": "ignav", "booking_mode": "HANDOFF"}
    road = {"offer_provider_id": "road_estimate", "booking_mode": "HANDOFF"}
    sim_bus = {"offer_provider_id": "sim_bus", "booking_mode": "SIMULATED"}
    assert booking_mode_for(flight, True) == "SIMULATED"  # real cached offer, booked through sim_supplier
    assert booking_mode_for(road, True) == "HANDOFF"
    assert booking_mode_for(sim_bus, True) == "SIMULATED"
    assert booking_mode_for(flight, False) == "HANDOFF"
    assert booking_mode_for(sim_bus, False) == "HANDOFF"  # never SIMULATED in Live (DB check enforces too)


def test_leg_actions():
    class L:
        status = "NOT_STARTED"
        booking_mode = "SIMULATED"

    assert leg_actions(L, saga_busy=False) == ["book"]
    assert leg_actions(L, saga_busy=True) == []
    L.status = "CONFIRMED"
    assert leg_actions(L, saga_busy=True) == ["cancel"]
    L.status, L.booking_mode = "CANCELLING", "HANDOFF"
    assert leg_actions(L, saga_busy=False) == ["handoff_open", "handoff_confirm"]
    # a handoff leg never takes the Saga slot, so another leg's running Saga does not hide its booking link
    L.status = "NOT_STARTED"
    assert leg_actions(L, saga_busy=True) == ["book"]


@pytest.mark.parametrize("ref", ["4512367890", "TS7K2M91", "PNR-4412", "AB 12 CD", " 8812345670 "])
def test_reference_accepts_supplier_references(ref):
    from app.booking.orchestrator import clean_reference

    assert clean_reference(ref) == ref.strip()


@pytest.mark.parametrize("ref", [None, "", "   ", "done", "ok", "yes booked", "X1", "12", "a" * 65, "<pnr>"])
def test_reference_rejects_filler_words_and_junk(ref):
    from app.booking.orchestrator import clean_reference
    from app.errors import ValidationFailed

    with pytest.raises(ValidationFailed):
        clean_reference(ref)


# ------------------------------------------------------------------ anchored search + dependencies


@pytest.fixture
def ref():
    return RefData.from_rows(reference_rows())


async def test_anchored_alternatives_respect_deadline_and_demo_isolation(ref):
    reg = registry()
    after = datetime.combine(D, datetime.min.time(), tzinfo=IST)
    demo = await anchored.find_alternatives(
        ref,
        reg,
        mode=Mode.BUS,
        from_city="city:dehradun",
        to_city="city:delhi",
        dates=[D],
        is_demo=True,
        pax=1,
        depart_after=after,
        next_leg=None,
    )
    live = await anchored.find_alternatives(
        ref,
        reg,
        mode=Mode.BUS,
        from_city="city:dehradun",
        to_city="city:delhi",
        dates=[D],
        is_demo=False,
        pax=1,
        depart_after=after,
        next_leg=None,
    )
    assert demo and any(a.option.is_simulated for a in demo)
    assert not any(a.option.is_simulated for a in live)
    for a in live:
        if a.option.offer_provider_id == "road_estimate":
            assert a.risk == RiskLevel.RISKY  # flexible road timing never presented as safe
    # a deadline: every alternative must still make a connection departing at 14:30
    nxt = demo[0].option.model_copy(
        update={
            "depart_at": datetime.combine(D, datetime.min.time(), tzinfo=IST)
            + timedelta(hours=14, minutes=30),
            "from_loc": demo[0].option.to_loc,
            "mode": Mode.FLIGHT,
        }
    )
    con = await anchored.find_alternatives(
        ref,
        reg,
        mode=Mode.BUS,
        from_city="city:dehradun",
        to_city="city:delhi",
        dates=[D],
        is_demo=True,
        pax=1,
        depart_after=after,
        next_leg=nxt,
    )
    for a in con:
        assert a.margin_min is not None and a.margin_min >= 0
        assert a.option.arrive_at <= nxt.depart_at


def test_dependencies_connection_and_check_in(ref):
    from tests.unit.route_engine.test_engine import FakeFlights  # noqa: F401 — fixture module import

    class Leg:
        def __init__(self, a, b, mode):
            self.from_city, self.to_city, self.from_loc, self.to_loc = a, b, a, b
            self.mode = mode
            self.provenance = None

    legs = [Leg("x", "y", Mode.BUS), Leg("y", "z", Mode.FLIGHT)]
    import app.booking.dependencies as d

    d.required_buffer, orig = (lambda a, b, tr, same=False: 120 + tr), d.required_buffer
    try:
        out = deps.build(legs, [30], hotel_seq=3)
    finally:
        d.required_buffer = orig
    assert [(x.upstream_seq, x.downstream_seq, x.kind) for x in out] == [
        (1, 2, "connection"),
        (2, 3, "check_in"),
    ]
    assert out[0].min_buffer_min == 150


# ------------------------------------------------------------------ recovery wording + fees


def test_recovery_explanation_is_factual():
    from app.services.recovery_service import explanation

    class Leg:
        seq, mode, status = 1, "BUS", "FAILED"

    rec = {
        "title": "Take Himgiri (demo) at 09:30",
        "feasibility": {"risk_level": "TIGHT", "margin_min": 45},
        "requires_approval": False,
    }
    txt = explanation(Leg, [rec], rec)
    assert "Leg 1 (bus) could not be booked" in txt and "45 min" in txt and "tight" in txt
    assert "No alternative" in explanation(Leg, [], None)


def test_cancel_estimate_uses_stored_fare_rules():
    from app.booking.orchestrator import estimate_cancel

    class B:
        amount_minor = 600000
        confirmation_source = "SIMULATED"
        fare_rules = {"cancellation": [{"hours_before_departure": 24, "fee_pct": 50, "flat_fee_minor": 0}]}

    class L:
        depart_at = NOW + timedelta(hours=10)

    from app import clock

    clock.freeze(NOW)
    est = estimate_cancel(B, L)
    assert est["fee_minor"] is not None and est["refund_minor"] == 600000 - est["fee_minor"]
    assert est["fee_note"] == "Simulated fee (demo)"

    class U(B):
        confirmation_source = "USER_REPORTED"

    assert estimate_cancel(U, L)["fee_minor"] is None  # never invent a fee for an external booking
