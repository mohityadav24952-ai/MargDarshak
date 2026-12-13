"""P2 API (needs TEST_DATABASE_URL): DDN→BLR ≥3 options in Demo, zero simulated in Live, ownership,
alternatives, interrupted runs, SEARCH_BUSY. Inventory is fixture-backed (fake flights, memory timetable)."""

from __future__ import annotations

import asyncio
import uuid
from datetime import timedelta

import pytest

from app import clock
from app.providers import registry as registry_mod
from app.route_engine.engine import RefData
from app.services import search_service
from tests.conftest import requires_db
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import D, registry

pytestmark = requires_db

REQ = {
    "origin_id": "city:dehradun",
    "destination_id": "city:bengaluru",
    "depart_date": D.isoformat(),
    "passengers": {"adults": 1, "children": 0},
}


def ik() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.fixture(autouse=True)
def _fixture_inventory(seeded):
    registry_mod.set_registry(registry())
    search_service.set_ref(RefData.from_rows(reference_rows()))
    clock.freeze(clock.now().replace(year=2027, month=1, day=10))
    yield
    registry_mod.set_registry(None)
    search_service.set_ref(None)


async def _run(client, headers, demo=True) -> dict:
    if not demo:
        await client.patch("/api/v1/sessions/me", json={"demo_mode": False}, headers={**headers, **ik()})
    ss = (await client.post("/api/v1/planner/sessions", headers={**headers, **ik()})).json()
    assert ss["is_demo"] is demo and ss["state"]["status"] == "collecting"
    st = await client.put(
        f"/api/v1/planner/sessions/{ss['id']}/requirements", json=REQ, headers={**headers, **ik()}
    )
    assert st.status_code == 200 and st.json()["status"] == "ready", st.text
    r = await client.post(f"/api/v1/planner/sessions/{ss['id']}/search", headers={**headers, **ik()})
    assert r.status_code == 202, r.text
    run_id = r.json()["run_id"]
    for _ in range(100):
        run = (await client.get(f"/api/v1/searches/{run_id}", headers=headers)).json()
        if run["status"] != "running":
            return run
        await asyncio.sleep(0.1)
    pytest.fail("search did not finish")


async def test_demo_ddn_blr_three_options(client, session_headers):
    run = await _run(client, session_headers)
    assert run["status"] == "completed" and len(run["options"]) >= 3
    assert any(o["contains_simulated"] for o in run["options"])
    assert run["progress"] and run["explanation"]


async def test_live_zero_simulated(client, session_headers):
    run = await _run(client, session_headers, demo=False)
    assert run["status"] == "completed"
    for o in run["options"]:
        assert not o["contains_simulated"]
        assert all(not leg["is_simulated"] for leg in o["legs"])
    assert all(p["simulated_count"] == 0 for p in run["progress"])


async def test_option_alternatives_and_ownership(client, session_headers):
    run = await _run(client, session_headers)
    opt = next(o for o in run["options"] if o["contains_simulated"])
    r = await client.get(
        f"/api/v1/options/{opt['id']}/legs/1/alternatives?filters=ac:true", headers=session_headers
    )
    assert r.status_code == 200 and any(g["kind"] == "simulated" for g in r.json()["groups"])
    other = (await client.post("/api/v1/sessions", headers=ik())).json()
    r = await client.get(f"/api/v1/options/{opt['id']}", headers={"X-Session-Token": other["token"]})
    assert r.status_code == 404


async def test_incomplete_requirements_rejected(client, session_headers):
    ss = (await client.post("/api/v1/planner/sessions", headers={**session_headers, **ik()})).json()
    r = await client.post(f"/api/v1/planner/sessions/{ss['id']}/search", headers={**session_headers, **ik()})
    assert r.status_code == 400 and "missing_fields" in r.json()["error"]["details"]


async def test_interrupted_run_reported_failed(client, session_headers, db):
    from sqlalchemy import update

    from app.db_models import SearchRun

    run = await _run(client, session_headers)
    await db.execute(
        update(SearchRun)
        .where(SearchRun.id == uuid.UUID(run["id"]))
        .values(status="running", heartbeat_at=clock.now() - timedelta(seconds=90))
    )
    await db.commit()
    r = (await client.get(f"/api/v1/searches/{run['id']}", headers=session_headers)).json()
    assert r["status"] == "failed" and r["interrupted"] is True
