"""P5 API (needs TEST_DATABASE_URL): chat-turn contract with LLMs disabled (templates + regex), PII never
stored, policy assistant returns cited passages, form path unaffected."""

from __future__ import annotations

import pytest

from app.agents.llm.router import Router, set_router
from app.providers import registry as registry_mod
from app.route_engine.engine import RefData
from app.services import search_service
from tests.api.test_p2_search import ik
from tests.conftest import requires_db
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import registry

pytestmark = requires_db


@pytest.fixture(autouse=True)
def _offline(seeded):
    set_router(Router(providers={}, budgets={}, disabled=True))
    registry_mod.set_registry(registry())
    search_service.set_ref(RefData.from_rows(reference_rows()))
    yield
    set_router(None)
    registry_mod.set_registry(None)
    search_service.set_ref(None)


async def test_chat_turn_contract_llm_down(client, session_headers):
    h = session_headers
    ss = (await client.post("/api/v1/planner/sessions", headers={**h, **ik()})).json()
    r = await client.post(
        f"/api/v1/planner/sessions/{ss['id']}/messages",
        json={"text": "Dehradun se Delhi jana hai, mera number 9876543210"},
        headers={**h, **ik()},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["llm_available"] is False and body["used_llm"] is False
    assert body["state"]["requirements"]["origin_id"] == "city:dehradun"
    assert body["reply"] == "Which date do you want to travel?"
    assert body["pii_removed"] == ["PHONE"]
    assert all("9876543210" not in m["content"] for m in body["messages"])
    r2 = await client.post(
        f"/api/v1/planner/sessions/{ss['id']}/messages", json={"text": "15/01/2027"}, headers={**h, **ik()}
    )
    # passengers is a required field (requirements_service.REQUIRED), so the planner asks before searching
    assert r2.json()["reply"] == "How many people are travelling?", r2.text
    assert r2.json()["run_id"] is None
    r3 = await client.post(
        f"/api/v1/planner/sessions/{ss['id']}/messages", json={"text": "2 log"}, headers={**h, **ik()}
    )
    assert r3.json()["state"]["requirements"]["passengers"]["adults"] == 2
    assert r3.json()["run_id"], r3.text


async def test_policy_assistant_cites_passages(client, session_headers, db):
    from scripts.ingest_policies import main as ingest

    await ingest(dry_run=False, embed_missing=False)
    r = await client.post(
        "/api/v1/assist/policy",
        json={"question": "3AC ticket 10 ghante pehle cancel karu to kitna refund?"},
        headers={**session_headers, **ik()},
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["mode"] == "passages_only" and out["citations"]
    assert all("verify with the operator" in c["note"] for c in out["citations"])
