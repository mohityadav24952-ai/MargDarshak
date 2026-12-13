"""§13.3 simulators: ledger-only writes, idempotent replay, every §11.4 fault, capacity, fees, rooms."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from app import clock
from app.domain.enums import Mode
from app.providers.base import BookRequest, CancelRequest, DemoIsolationError, ProviderTimeout
from app.providers.hotels.osm import Property, handoff_url
from app.providers.simulated import bus_inventory
from app.providers.simulated.bus_inventory import SimBusAdapter
from app.providers.simulated.faults import MemoryFaults
from app.providers.simulated.hotel_rooms import SimRoomsAdapter, room_offers, stay_offer_snapshot
from app.providers.simulated.ledger import MemoryLedger
from app.providers.simulated.supplier import SimulatedSupplier, fee_for
from tests.unit.providers.test_trains_buses_registry import q

J = "11111111-1111-1111-1111-111111111111"
DEP = datetime(2027, 1, 15, 18, 30, tzinfo=UTC)
OFFER = {
    "option_ref": "r1",
    "service_id": "6E201",
    "price": {"min_minor": 500000, "max_minor": 500000},
    "depart_at": DEP.isoformat(),
}


def br(key="k-book-0001", offer=OFFER, pax=1, demo=True, seq=2) -> BookRequest:
    return BookRequest(
        idempotency_key=key,
        client_reference="leg-2",
        journey_id=J,
        leg_seq=seq,
        offer=offer,
        passengers=pax,
        is_demo=demo,
    )


def cr(ref, key="k-cancel-001", demo=True, seq=2) -> CancelRequest:
    return CancelRequest(
        idempotency_key=key,
        client_reference="leg-2",
        journey_id=J,
        leg_seq=seq,
        supplier_ref=ref,
        is_demo=demo,
    )


@pytest.fixture(autouse=True)
def _now():
    clock.freeze(datetime(2027, 1, 10, 9, 0, tzinfo=UTC))


async def test_book_idempotent_and_ledger_only():
    ledger = MemoryLedger()
    s = SimulatedSupplier(ledger)
    r1 = await s.book(br())
    r2 = await s.book(br())
    assert r1.status == "CONFIRMED" and r1 == r2 and r1.supplier_ref.startswith("SIM-")
    assert len(ledger.rows) == 1 and r1.amount_minor == 500000
    assert r1.fare_rules["source"] == "simulated"


async def test_refuses_live():
    for adapter in (
        SimulatedSupplier(MemoryLedger()),
        SimBusAdapter(MemoryLedger()),
        SimRoomsAdapter(MemoryLedger()),
    ):
        with pytest.raises(DemoIsolationError):
            await adapter.book(br(demo=False))
        with pytest.raises(DemoIsolationError):
            await adapter.cancel(cr("X", demo=False))


async def test_reject_fault():
    f = MemoryFaults()
    f.arm(J, 2, "book", "REJECT")
    r = await SimulatedSupplier(MemoryLedger(), f).book(br())
    assert r.status == "REJECTED" and r.reason == "SOLD_OUT"


async def test_timeout_then_confirm_is_found_by_status():
    f, ledger = MemoryFaults(), MemoryLedger()
    f.arm(J, 2, "book", "TIMEOUT_THEN_CONFIRM")
    s = SimulatedSupplier(ledger, f)
    with pytest.raises(ProviderTimeout):
        await s.book(br())
    st = await s.get_status("k-book-0001", None)
    assert st.status == "CONFIRMED"  # reconciliation finds exactly one booking
    again = await s.book(br())  # a (forbidden) blind retry would still not double-book
    assert again.supplier_ref == st.supplier_ref and len(ledger.rows) == 1


async def test_timeout_then_fail_has_no_record():
    f = MemoryFaults()
    f.arm(J, 2, "book", "TIMEOUT_THEN_FAIL")
    s = SimulatedSupplier(MemoryLedger(), f)
    with pytest.raises(ProviderTimeout):
        await s.book(br())
    assert (await s.get_status("k-book-0001", None)).status == "NOT_FOUND"


async def test_duplicate_confirm_flagged():
    f = MemoryFaults()
    f.arm(J, 2, "book", "DUPLICATE_CONFIRM")
    r = await SimulatedSupplier(MemoryLedger(), f).book(br())
    assert r.status == "CONFIRMED" and r.duplicate


async def test_cancel_fail_then_success_and_fee():
    f, ledger = MemoryFaults(), MemoryLedger()
    f.arm(J, 2, "cancel", "CANCEL_FAIL", uses=2)
    s = SimulatedSupplier(ledger, f)
    ref = (await s.book(br())).supplier_ref
    assert (await s.cancel(cr(ref))).status == "CANCEL_REJECTED"
    assert (await s.cancel(cr(ref))).status == "CANCEL_REJECTED"
    ok = await s.cancel(cr(ref))
    assert ok.status == "CANCELLED" and ok.fee_minor == 50000 and ok.refund_minor == 450000  # >72 h: 10 %
    assert (await s.cancel(cr(ref))) == ok  # idempotent
    assert (await s.cancel(cr("NOPE", key="k-cancel-002"))).status == "NOT_FOUND"


async def test_price_changed_quote():
    f = MemoryFaults()
    f.arm(J, 2, "quote", "PRICE_CHANGED", params={"pct": 12})
    s = SimulatedSupplier(MemoryLedger(), f)
    assert (await s.requote(br())).price.min_minor == 560000
    assert (await s.requote(br())).price.min_minor == 500000  # fault consumed


def test_fee_rules():
    rules = [{"hours_before_departure": 24, "fee_pct": 0.1}, {"hours_before_departure": 0, "fee_pct": 0.5}]
    now = DEP - timedelta(hours=30)
    assert fee_for(rules, 10000, DEP, now) == 1000
    assert fee_for(rules, 10000, DEP, DEP - timedelta(hours=2)) == 5000
    assert fee_for(rules, 10000, DEP, DEP + timedelta(hours=1)) == 10000  # after departure: no refund


async def test_sim_bus_sells_out():
    base = bus_inventory.generate(q(Mode.BUS))[0]
    offer = base.model_dump(mode="json")
    free = base.attributes.seats_available.value
    ledger = MemoryLedger()
    bus = SimBusAdapter(ledger)
    assert bus_inventory.base_free_seats(base.service_id) == free
    r = await bus.book(br(key="k-bus-all-seats", offer=offer, pax=free))
    assert r.status == "CONFIRMED"
    r2 = await bus.book(br(key="k-bus-one-more", offer=offer, pax=1))
    assert r2.status == "REJECTED" and r2.reason == "SOLD_OUT"
    after = await bus.search(q(Mode.BUS))
    assert after.simulated_options[0].attributes.seats_available.value == 0


def test_room_offers_deterministic_and_labelled():
    p = Property("osm:node/1", "city:bengaluru", "hotel", "Test Inn", 12.97, 77.59, stars=3)
    a = room_offers(p, date(2027, 1, 15), date(2027, 1, 17))
    assert a == room_offers(p, date(2027, 1, 15), date(2027, 1, 17))
    assert 2 <= len(a) <= 4 and all(o["provenance"] == "SIMULATED" and o["nights"] == 2 for o in a)
    snap = stay_offer_snapshot(p, a[0], date(2027, 1, 15), date(2027, 1, 17))
    assert snap["is_simulated"] and snap["price"]["min_minor"] == a[0]["total_minor"]
    assert room_offers(p, date(2027, 1, 15), date(2027, 1, 15)) == []
    with pytest.raises(DemoIsolationError):
        SimRoomsAdapter(MemoryLedger()).offers(p, date(2027, 1, 15), date(2027, 1, 16), is_demo=False)
    assert handoff_url(p, "Bengaluru").startswith("https://www.google.com/maps/search/?api=1&query=Test+Inn")
