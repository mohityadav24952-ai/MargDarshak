"""Planner graph with LLMs down (templates) and with a fake LLM (validated patch, unknown places asked)."""

from datetime import date

import httpx
import respx

from app.agents import planner_graph
from app.agents.llm.providers import ChatProvider
from app.agents.llm.router import Router
from tests.unit.agents.test_extraction_golden import lookup

TODAY = date(2027, 1, 13)


def router(up=True):
    p = {"groq": ChatProvider("groq", "https://groq.test/v1", "k", {"default": "m", "small": "s"})}
    return Router(p, budgets={}, disabled=not up)


def graph(r, store):
    async def validate(cur, patch):
        req = {**cur, **patch}
        missing = [f for f in ("origin_id", "destination_id", "depart_date") if not req.get(f)]
        store["req"] = req
        return req, missing, [], not missing and bool(patch)

    async def rag(q):
        return "policy answer", [{"id": "c1"}]

    return planner_graph.build_graph(r, lookup=lookup, validate=validate, rag=rag, today=TODAY)


async def test_llm_down_uses_templates_and_still_fills_requirements():
    store = {}
    g = graph(router(up=False), store)
    out = await g.ainvoke(
        {"last_user_text": "kal Dehradun se Delhi jana hai", "requirements": {}, "llm_trace": []}
    )
    assert out["intent"] == "requirements" and out["start_search"] is True
    assert store["req"]["origin_id"] == "city:dehradun" and "Searching" in out["reply"]
    out = await g.ainvoke({"last_user_text": "Delhi jana hai", "requirements": {}, "llm_trace": []})
    assert out["reply"] in (
        "Where are you starting from?",
        "Which date do you want to travel?",
        "Where do you want to go?",
    )


async def test_policy_question_routes_to_rag():
    g = graph(router(up=False), {})
    out = await g.ainvoke(
        {"last_user_text": "3AC ticket 10 ghante pehle cancel karu to kitna refund?", "llm_trace": []}
    )
    assert out["intent"] == "policy" and out["citations"] == [{"id": "c1"}]


def ok(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


@respx.mock
async def test_llm_extraction_validated_and_unknown_place_asked():
    respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[
            ok('{"intent":"requirements"}'),
            ok('{"origin":"Atlantis","destination":"Delhi","depart_date":"2027-01-20","adults":2}'),
        ]
    )
    store = {}
    g = graph(router(), store)
    out = await g.ainvoke(
        {"last_user_text": "Atlantis to Delhi on 20th, 2 of us", "requirements": {}, "llm_trace": []}
    )
    assert out["unresolved_places"] == ["Atlantis"] and "Atlantis" in out["reply"]
    assert store["req"]["destination_id"] == "city:delhi" and store["req"]["passengers"]["adults"] == 2
    assert store["req"]["depart_date"] == "2027-01-20"


@respx.mock
async def test_invalid_llm_output_falls_back_to_regex():
    respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[
            ok('{"intent":"requirements"}'),
            ok(
                '{"origin":"Delhi","budget_max_rupees":"lots"}'
            ),  # fails validation → no other provider → regex
        ]
    )
    store = {}
    g = graph(router(), store)
    out = await g.ainvoke({"last_user_text": "kal delhi se jaipur", "requirements": {}, "llm_trace": []})
    assert store["req"]["origin_id"] == "city:delhi" and store["req"]["destination_id"] == "city:jaipur"
    assert any(t.get("fallback") == "regex" for t in out["llm_trace"])
