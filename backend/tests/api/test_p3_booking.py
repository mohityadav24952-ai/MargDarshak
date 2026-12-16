"""P3/P4 booking, Saga, approvals and recovery through the API (needs TEST_DATABASE_URL).

Inventory: fixture-backed registry (fake cached flights DEL→BLR, memory timetable, simulated buses) with an
in-memory sim ledger and armed MemoryFaults, so every fault path of §11.4 is deterministic.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from app import clock
from app.booking import runner
from app.providers import registry as registry_mod
from app.providers.simulated.faults import MemoryFaults
from app.route_engine.engine import RefData
from app.services import search_service
from tests.api.test_p2_search import REQ, _run, ik
from tests.conftest import requires_db
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import registry

pytestmark = requires_db
FAULTS = MemoryFaults()


@pytest.fixture(autouse=True)
def _inventory(seeded):
    FAULTS.armed.clear()
    reg = registry()
    reg.faults = FAULTS
    registry_mod.set_registry(reg)
    search_service.set_ref(RefData.from_rows(reference_rows()))
    clock.freeze(clock.now().replace(year=2027, month=1, day=10))
    yield reg
    registry_mod.set_registry(None)
    search_service.set_ref(None)


async def _journey(client, h, demo=True, sim_first=True) -> dict:
    run = await _run(client, h, demo=demo)
    opts = run["options"]
    if demo and sim_first:
        opt = next(o for o in opts if o["legs"][0]["is_simulated"] and o["legs"][0]["mode"] == "BUS")
    else:
        opt = opts[0]
    r = await client.post("/api/v1/journeys", json={"option_id": opt["id"]}, headers={**h, **ik()})
    assert r.status_code == 201, r.text
    j = r.json()
    t = await client.put(
        f"/api/v1/journeys/{j['id']}/travellers",
        json={"travellers": [{"full_name": "Test Person"}]},
        headers={**h, **ik()},
    )
    assert t.status_code == 200, t.text
    return t.json()


async def _settle(client, h, jid, advance: timedelta | None = None) -> dict:
    """Run due steps until the journey's saga stops running. `advance` moves the frozen clock on each poll so
    retries and reconciliation scheduled for later become due (the test controls time; bounded at 80 polls)."""
    for _ in range(80):
        await runner.run(max_steps=50, wait_for_future=False)
        j = (await client.get(f"/api/v1/journeys/{jid}", headers=h)).json()
        if not j["active_saga"] or j["active_saga"]["status"] != "RUNNING":
            return j
        if advance:
            clock.freeze(clock.now() + advance)
        await asyncio.sleep(0.05)
    return j


async def test_live_journey_is_all_handoff_never_simulated(client, session_headers):
    j = await _journey(client, session_headers, demo=False)
    assert j["is_demo"] is False
    assert all(leg["booking_mode"] == "HANDOFF" and not leg["is_simulated"] for leg in j["legs"])


async def test_book_leg_confirms_through_simulator_with_label(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    leg = j["legs"][0]
    r = await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/book", headers={**h, **ik()})
    assert r.status_code == 202, r.text
    j = await _settle(client, h, j["id"])
    leg = next(x for x in j["legs"] if x["seq"] == 1)
    assert leg["status"] == "CONFIRMED"
    b = leg["active_booking"]
    assert (
        b["confirmation_source"] == "SIMULATED"
        and b["is_demo_booking"]
        and b["supplier_ref"].startswith("SIM")
    )
    evs = (await client.get(f"/api/v1/journeys/{j['id']}/events", headers=h)).json()["events"]
    types = [e["type"] for e in evs]
    assert "BOOK_REQUESTED" in types and "SUPPLIER_CONFIRMED" in types
    assert all("Test Person" not in str(e["payload"]) for e in evs)  # no PII in the audit trail


async def test_book_requires_travellers(client, session_headers):
    h = session_headers
    run = await _run(client, h)
    j = (
        await client.post(
            "/api/v1/journeys", json={"option_id": run["options"][0]["id"]}, headers={**h, **ik()}
        )
    ).json()
    r = await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "TRAVELLERS_REQUIRED"


async def test_sold_out_opens_recovery_and_rebooks(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    FAULTS.arm(j["id"], 1, "book", "REJECT", {"reason": "SOLD_OUT"})
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"])
    assert next(x for x in j["legs"] if x["seq"] == 1)["status"] == "FAILED"
    # An open recovery case derives RECOVERING (§6.2; tests/unit/domain/test_state_machine.py); AT_RISK is the
    # moment before the case exists, which is no longer observable because both commit together (D-022).
    assert j["status"] == "RECOVERING" and j["open_recovery_case_id"]
    case = (await client.get(f"/api/v1/recovery/{j['open_recovery_case_id']}", headers=h)).json()
    assert case["status"] == "OPTIONS_READY" and case["options"] and case["explanation"]
    rebook = next(o for o in case["options"] if o["kind"] == "REBOOK_LEG" and not o["requires_approval"])
    r = await client.post(
        f"/api/v1/recovery/{case['id']}/choose", json={"option_id": rebook["id"]}, headers={**h, **ik()}
    )
    assert r.status_code == 200 and r.json()["saga_id"], r.text
    j = await _settle(client, h, j["id"])
    active = [x for x in j["legs"] if x["is_active"]]
    old = next(x for x in j["legs"] if not x["is_active"])
    assert old["status"] == "REPLACED" and old["replaced_by_leg_id"]
    assert next(x for x in active if x["seq"] == 1)["status"] in ("CONFIRMED", "HANDOFF_REQUIRED")


async def test_timeout_after_commit_reconciles_to_exactly_one_booking(client, session_headers, _inventory):
    h = session_headers
    j = await _journey(client, h)
    FAULTS.arm(j["id"], 1, "book", "TIMEOUT_THEN_CONFIRM")
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    # time passes while we wait, so the reconcile scheduled after the timeout (2-15 s backoff) becomes due
    j = await _settle(client, h, j["id"], advance=timedelta(seconds=5))
    leg = next(x for x in j["legs"] if x["seq"] == 1)
    assert leg["status"] == "CONFIRMED"
    ledger = _inventory.ledger
    assert len([r for r in ledger.rows if r["operation"] == "book"]) == 1


async def test_cancel_needs_hash_matching_unexpired_approval(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"])
    leg = next(x for x in j["legs"] if x["seq"] == 1)
    a = (
        await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/cancel", headers={**h, **ik()})
    ).json()
    assert a["kind"] == "CANCEL_CONFIRMED" and a["status"] == "PENDING"
    bad = await client.post(
        f"/api/v1/approvals/{a['id']}/decision",
        json={"decision": "approve", "payload_hash": "0" * 64},
        headers={**h, **ik()},
    )
    assert bad.status_code == 409 and bad.json()["error"]["code"] == "APPROVAL_INVALID"
    clock.freeze(clock.now() + timedelta(minutes=31))
    late = await client.post(
        f"/api/v1/approvals/{a['id']}/decision",
        json={"decision": "approve", "payload_hash": a["payload_hash"]},
        headers={**h, **ik()},
    )
    assert late.status_code == 409
    j = (await client.get(f"/api/v1/journeys/{j['id']}", headers=h)).json()
    assert next(x for x in j["legs"] if x["seq"] == 1)["status"] == "CONFIRMED"  # back to its prior status
    a2 = (
        await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/cancel", headers={**h, **ik()})
    ).json()
    ok = await client.post(
        f"/api/v1/approvals/{a2['id']}/decision",
        json={"decision": "approve", "payload_hash": a2["payload_hash"]},
        headers={**h, **ik()},
    )
    assert ok.status_code == 200, ok.text
    j = await _settle(client, h, j["id"])
    assert next(x for x in j["legs"] if x["seq"] == 1)["status"] == "CANCELLED"


async def test_one_active_saga_per_journey(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    r1 = await client.post(f"/api/v1/journeys/{j['id']}/book-all", headers={**h, **ik()})
    r2 = await client.post(f"/api/v1/journeys/{j['id']}/book-all", headers={**h, **ik()})
    assert r1.status_code == 202
    assert r2.status_code == 409 and r2.json()["error"]["code"] in ("SAGA_ACTIVE", "LEG_NOT_BOOKABLE")


async def test_restart_recovery_reconciles_instead_of_rebooking(client, session_headers, db, _inventory):
    from sqlalchemy import update

    from app.db_models import SagaStep

    h = session_headers
    j = await _journey(client, h)
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    # simulate a crash mid-step: RUNNING with an expired lease
    await db.execute(
        update(SagaStep).values(status="RUNNING", lease_until=clock.now() - timedelta(seconds=1))
    )
    await db.commit()
    await runner.recover()
    j = await _settle(client, h, j["id"])
    assert len([r for r in _inventory.ledger.rows if r["operation"] == "book"]) <= 1


async def test_demo_endpoints_refuse_live_sessions(client, session_headers):
    h = session_headers
    await client.patch("/api/v1/sessions/me", json={"demo_mode": False}, headers={**h, **ik()})
    r = await client.get("/api/v1/demo/scenarios", headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "DEMO_ONLY"


async def test_itinerary_ics(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    r = await client.get(f"/api/v1/journeys/{j['id']}/itinerary?format=ics", headers=h)
    assert r.status_code == 200 and r.text.startswith("BEGIN:VCALENDAR")
    assert "Test Person" not in r.text


_ = REQ


async def test_status_derivation_is_serialised_on_the_journey_row(client, session_headers):
    """D-022: a second refresh_status waits for an open one, so a stale read can't overwrite a newer status
    (the lost update behind an intermittent BOOKING_IN_PROGRESS after a failed step)."""
    import uuid as _uuid

    from app.db import session_factory
    from app.db_models import Journey
    from app.services import due

    j = await _journey(client, session_headers)
    jid = _uuid.UUID(j["id"])
    async with session_factory()() as a, session_factory()() as b:
        await due.refresh_status(a, await a.get(Journey, jid))  # holds the row lock until commit
        waiting = asyncio.create_task(due.refresh_status(b, await b.get(Journey, jid)))
        await asyncio.sleep(1.5)
        assert not waiting.done()  # blocked on the lock, not reading the legs in parallel
        await a.commit()
        assert await asyncio.wait_for(waiting, timeout=30)
        await b.commit()


async def test_calendar_offers_only_confirmed_tickets_demo(client, session_headers):
    """D-027: nothing before booking; the simulator-confirmed demo leg is an event labelled Demo; .ics has the
    chosen reminders and the leg id as UID; no traveller name anywhere."""
    h = session_headers
    j = await _journey(client, h)
    cal = (await client.get(f"/api/v1/journeys/{j['id']}/calendar", headers=h)).json()
    assert cal["events"] == [] and cal["whole_journey"] is None
    assert {x["reason"] for x in cal["left_out"]} == {"Not booked yet."}
    r = await client.get(f"/api/v1/journeys/{j['id']}/calendar.ics", headers=h)
    assert r.status_code == 404

    leg = j["legs"][0]
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/book", headers={**h, **ik()})
    await _settle(client, h, j["id"])
    cal = (await client.get(f"/api/v1/journeys/{j['id']}/calendar", headers=h)).json()
    assert [e["leg_id"] for e in cal["events"]] == [leg["id"]]
    ev = cal["events"][0]
    assert ev["title"].startswith("[Demo] ") and ev["is_demo_booking"]
    assert "No ticket was issued." in ev["details"]
    assert ev["google_url"].startswith("https://calendar.google.com/calendar/render?action=TEMPLATE")
    assert cal["whole_journey"]["title"].startswith("[Demo] ")

    r = await client.get(
        f"/api/v1/journeys/{j['id']}/calendar.ics?reminder=180&reminder=1440&leg={leg['id']}", headers=h
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert f"UID:{leg['id']}@margdarshak" in r.text and r.text.count("BEGIN:VALARM") == 2
    assert "Test Person" not in r.text and "Test Person" not in str(cal)
    bad = await client.get(f"/api/v1/journeys/{j['id']}/calendar.ics?reminder=7", headers=h)
    assert bad.status_code in (400, 422)


async def test_calendar_handoff_counts_only_after_the_traveller_reports_it_booked(client, session_headers):
    h = session_headers
    j = await _journey(client, h, demo=False)
    leg = j["legs"][0]
    base = f"/api/v1/journeys/{j['id']}/legs/{leg['id']}"
    await client.post(f"{base}/book", headers={**h, **ik()})
    await client.post(f"{base}/handoff/opened", headers={**h, **ik()})
    cal = (await client.get(f"/api/v1/journeys/{j['id']}/calendar", headers=h)).json()
    assert cal["events"] == []
    assert any(x["reason"].startswith("Not confirmed yet") for x in cal["left_out"])

    r = await client.post(
        f"{base}/handoff/confirm", json={"outcome": "booked", "reference": "PNR4412"}, headers={**h, **ik()}
    )
    assert r.status_code == 200, r.text
    cal = (await client.get(f"/api/v1/journeys/{j['id']}/calendar", headers=h)).json()
    ev = next(e for e in cal["events"] if e["leg_id"] == leg["id"])
    assert not ev["title"].startswith("[Demo]") and ev["booking_ref"] == "PNR4412"
    assert "booked by you on the provider's site" in ev["details"]


async def test_flight_position_for_a_non_flight_leg_is_unsupported(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    leg = next(x for x in j["legs"] if x["mode"] != "FLIGHT")
    r = await client.get(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/flight-position", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "unsupported" and r.json()["position"] is None


async def test_second_leg_fails_after_first_confirmed_never_reports_all_booked(client, session_headers):
    """Task: first leg succeeds, a later leg fails -> the journey is not booked; recovery opens; the confirmed
    leg keeps its booking (no silent rollback, no false 'all confirmed')."""
    h = session_headers
    j = await _journey(client, h)
    sims = [x for x in j["legs"] if x["booking_mode"] == "SIMULATED" and x["kind"] == "transport"]
    assert len(sims) >= 2, "fixture must offer a demo option with two simulated legs"
    later = max(sims, key=lambda x: x["seq"])
    FAULTS.arm(j["id"], later["seq"], "book", "REJECT", {"reason": "SOLD_OUT"})
    r = await client.post(f"/api/v1/journeys/{j['id']}/book-all", headers={**h, **ik()})
    assert r.status_code == 202, r.text
    j = await _settle(client, h, j["id"])
    by = {x["seq"]: x for x in j["legs"] if x["is_active"] or x["seq"] == later["seq"]}
    assert by[later["seq"]]["status"] == "FAILED" or not by[later["seq"]]["is_active"]
    # Scarcity order may book the failing leg first; any other leg is either confirmed or untouched.
    assert all(
        x["status"] in ("CONFIRMED", "NOT_STARTED", "REPLACED") for x in j["legs"] if x["seq"] != later["seq"]
    )
    assert j["status"] not in ("BOOKED", "CONFIRMED", "COMPLETED")
    assert j["open_recovery_case_id"]


async def test_cancel_failure_keeps_the_booking_confirmed_and_says_so(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    await client.post(f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book", headers={**h, **ik()})
    j = await _settle(client, h, j["id"])
    leg = next(x for x in j["legs"] if x["seq"] == 1)
    assert leg["status"] == "CONFIRMED"
    FAULTS.arm(j["id"], 1, "cancel", "CANCEL_FAIL", {}, uses=10)  # every retry is rejected too
    a = (
        await client.post(f"/api/v1/journeys/{j['id']}/legs/{leg['id']}/cancel", headers={**h, **ik()})
    ).json()
    ok = await client.post(
        f"/api/v1/approvals/{a['id']}/decision",
        json={"decision": "approve", "payload_hash": a["payload_hash"]},
        headers={**h, **ik()},
    )
    assert ok.status_code == 200, ok.text
    j = await _settle(client, h, j["id"], advance=timedelta(minutes=10))
    leg = next(x for x in j["legs"] if x["seq"] == 1)
    assert leg["status"] == "CANCEL_FAILED"
    assert leg["active_booking"]["status"] != "CANCELLED"


async def test_duplicate_book_request_with_same_key_starts_one_saga(client, session_headers):
    h = session_headers
    j = await _journey(client, h)
    key = ik()
    url = f"/api/v1/journeys/{j['id']}/legs/{j['legs'][0]['id']}/book"
    r1 = await client.post(url, headers={**h, **key})
    r2 = await client.post(url, headers={**h, **key})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    j = await _settle(client, h, j["id"])
    assert sum(1 for x in j["legs"] if x["active_booking"]) == 1
