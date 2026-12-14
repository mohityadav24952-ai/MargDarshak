"""Agentic layer against the test database (D-022): results questions answered from this session's stored
options only, conversation memory read from chat history, hybrid retrieval using vectors. LLMs are mocked
or disabled; embeddings are deterministic fakes. No provider is called."""

from __future__ import annotations

import hashlib

import httpx
import pytest
import respx
from sqlalchemy import text

from app import clock
from app.agents.llm.providers import ChatProvider
from app.agents.llm.router import Router, set_router
from app.providers import registry as registry_mod
from app.rag.retriever import retrieve
from app.route_engine.engine import RefData
from app.services import search_service
from tests.api.test_p2_search import _run, ik
from tests.conftest import requires_db
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import registry

pytestmark = requires_db


def fake_vec(s: str) -> list[float]:
    """Deterministic 768-d vector: words hashed into buckets, so texts sharing words point the same way."""
    v = [0.0] * 768
    for w in s.lower().split():
        v[int(hashlib.sha1(w.encode()).hexdigest(), 16) % 768] += 1.0
    return v


async def fake_embed(texts, **_):
    return [fake_vec(t) for t in texts]


@pytest.fixture(autouse=True)
def _fixture_inventory(seeded):
    registry_mod.set_registry(registry())
    search_service.set_ref(RefData.from_rows(reference_rows()))
    clock.freeze(clock.now().replace(year=2027, month=1, day=10))
    yield
    registry_mod.set_registry(None)
    search_service.set_ref(None)


@pytest.fixture
def offline_router():
    set_router(Router(providers={}, budgets={}, disabled=True))
    yield
    set_router(None)


async def test_results_question_uses_this_sessions_options(client, session_headers, offline_router):
    run = await _run(client, session_headers)
    first = run["options"][0]
    ss_id = run["search_session_id"]
    r = await client.post(
        f"/api/v1/planner/sessions/{ss_id}/messages",
        json={"text": "option 1 kyun recommended hai?"},
        headers={**session_headers, **ik()},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["used_llm"] is False
    assert body["reply"].startswith("Option 1")
    assert f"₹{first['cost']['min_minor'] // 100:,}" in body["reply"]  # a stored price, not an invented one

    # another session cannot see these results through the planner
    other = (await client.post("/api/v1/sessions", headers=ik())).json()["token"]
    h2 = {"X-Session-Token": other}
    ss2 = (await client.post("/api/v1/planner/sessions", headers={**h2, **ik()})).json()
    r2 = await client.post(
        f"/api/v1/planner/sessions/{ss2['id']}/messages",
        json={"text": "option 1 kyun?"},
        headers={**h2, **ik()},
    )
    assert "no results" in r2.json()["reply"]


@respx.mock
async def test_conversation_memory_reaches_the_llm_scrubbed(client, session_headers):
    route = respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": '{"intent": "smalltalk"}'}}]}
        )
    )
    set_router(
        Router(
            {"groq": ChatProvider("groq", "https://groq.test/v1", "k", {"default": "m", "small": "m"})},
            budgets={},
            disabled=False,
        )
    )
    try:
        h = session_headers
        ss = (await client.post("/api/v1/planner/sessions", headers={**h, **ik()})).json()
        url = f"/api/v1/planner/sessions/{ss['id']}/messages"
        await client.post(
            url, json={"text": "Dehradun se Delhi, call me on 9876543210"}, headers={**h, **ik()}
        )
        await client.post(url, json={"text": "thanks"}, headers={**h, **ik()})
    finally:
        set_router(None)
    import json

    last = json.loads(route.calls[-1].request.content)["messages"]
    contents = [m["content"] for m in last[1:]]
    assert contents[-1] == "thanks"
    assert any("Dehradun se Delhi" in c for c in contents[:-1])  # earlier turn sent as context
    assert not any("9876543210" in c for c in contents)  # scrubbed before storage, so never in history


async def test_hybrid_retrieval_uses_vectors(db):
    from scripts.ingest_policies import main as ingest

    await ingest(dry_run=False, embed_missing=False)
    rows = (await db.execute(text("select id, heading_path || ' ' || content from policy_chunks"))).all()
    assert rows
    for cid, body in rows:
        await db.execute(
            text("update policy_chunks set embedding = cast(:v as vector) where id = :id"),
            {"v": str(fake_vec(body)), "id": cid},
        )
    await db.commit()
    passages, used = await retrieve(db, "3AC ticket cancel refund before departure", embedder=fake_embed)
    assert used is True and passages
    assert any("refund" in (p.title + p.heading_path).lower() for p in passages[:3])
    from app.rag import guard

    for q, h in (
        ("3AC ticket 10 ghante pehle cancel karu to kitna refund?", 10),
        ("cancel 2 hours before", 2),
    ):
        top, _ = await retrieve(db, q, embedder=fake_embed)
        assert any(guard.band_matches(h, p.heading_path) for p in top), (
            q
        )  # the band that applies is retrieved
    again = await ingest(dry_run=False, embed_missing=False)  # idempotent: unchanged docs keep their vectors
    left = (await db.execute(text("select count(*) from policy_chunks where embedding is null"))).scalar()
    assert left == 0, again
