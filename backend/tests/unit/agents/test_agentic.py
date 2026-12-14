"""Agentic layer (D-022): strict schemas, token budgets, history trimming, bounded tool loop, read-only tools,
grounded results Q&A and conversation memory. Offline only: respx mocks, fake data, no provider calls."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
import respx

from app.agents import planner_graph, results_qa
from app.agents.llm.providers import ChatProvider
from app.agents.llm.router import (
    MAX_TOOL_CALLS_PER_ROUND,
    MAX_TOOL_RESULT_CHARS,
    TASKS,
    AllProvidersFailed,
    MemoryBudget,
    Router,
    chain_for,
    trim_messages,
)
from app.agents.tools import TOOL_SPECS, ResultsContext
from app.config import DEFAULT_LLM_DAILY_TOKENS, Settings
from tests.unit.agents.test_extraction_golden import lookup

MSG = [{"role": "system", "content": "s"}, {"role": "user", "content": "kal Delhi se Agra"}]


def ok(content=None, tool_calls=None, usage=None):
    msg: dict = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    body: dict = {"choices": [{"message": msg}]}
    if usage:
        body["usage"] = usage
    return httpx.Response(200, json=body)


def call(cid, name, args="{}"):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": args}}


def prov(name, model="m", **kw):
    return ChatProvider(name, f"https://{name}.test/v1", "k", {"default": model, "small": model}, **kw)


def body_of(route, i=-1):
    return json.loads(route.calls[i].request.content)


# ---------------------------------------------------------------- strict structured outputs


@respx.mock
async def test_strict_schema_sent_to_supporting_model_and_still_validated():
    route = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok('{"intent": "policy"}'))
    r = Router(
        {"groq": prov("groq", "openai/gpt-oss-20b", strict_schema_models=("openai/gpt-oss",))},
        budgets={},
        disabled=False,
    )
    out, _ = await r.complete_json("classify_intent", MSG, lambda d: d["intent"])
    rf = body_of(route)["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True
    schema = rf["json_schema"]["schema"]
    assert schema["additionalProperties"] is False and schema["required"] == ["intent"]
    assert out == "policy"


@respx.mock
async def test_schema_rejected_retries_same_provider_in_json_mode_without_tripping():
    route = respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[httpx.Response(400, json={"error": "bad schema"}), ok('{"intent": "select"}')]
    )
    r = Router(
        {"groq": prov("groq", "openai/gpt-oss-20b", strict_schema_models=("openai/gpt-oss",))},
        budgets={},
        disabled=False,
    )
    out, res = await r.complete_json("classify_intent", MSG, lambda d: d["intent"])
    assert out == "select" and res.provider == "groq" and route.call_count == 2
    assert body_of(route, 1)["response_format"] == {"type": "json_object"}
    assert not r._circuit_open("groq")


@respx.mock
async def test_non_strict_model_gets_json_mode_and_invalid_output_moves_on():
    g = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok('{"intent": 7}'))
    c = respx.post("https://cloudflare.test/v1/chat/completions").mock(
        return_value=ok('{"intent": "policy"}')
    )
    r = Router(
        {"groq": prov("groq", "llama"), "cloudflare": prov("cloudflare", supports_json_mode=False)},
        budgets={},
        disabled=False,
    )

    def validate(d):
        if not isinstance(d["intent"], str):
            raise ValueError("bad")
        return d["intent"]

    out, res = await r.complete_json("classify_intent", MSG, validate)
    assert body_of(g)["response_format"] == {"type": "json_object"}
    assert "response_format" not in body_of(c)  # Cloudflare JSON mode off: prompt + validation only
    assert out == "policy" and res.provider == "cloudflare"


# ---------------------------------------------------------------- token budgets


@respx.mock
async def test_daily_token_budget_records_usage_and_skips_provider_when_spent():
    respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=ok("Which date?", usage={"prompt_tokens": 80, "completion_tokens": 30})
    )
    cf = respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("When?"))
    budget = MemoryBudget()
    r = Router(
        {"groq": prov("groq"), "cloudflare": prov("cloudflare")},
        budget=budget,
        budgets={"groq": 100, "cloudflare": 100},
        token_budgets={"groq": 100},
        disabled=False,
    )
    first = await r.complete("ask_clarification", MSG, use_cache=False)
    assert first.provider == "groq"
    day = r._day()
    assert await budget.usage("llm_tokens:groq", "global", day) == 110
    second = await r.complete("ask_clarification", MSG, use_cache=False)
    assert second.provider == "cloudflare" and cf.call_count == 1
    assert await budget.usage("llm_tokens:cloudflare", "global", day) > 0  # estimated without usage data


def test_token_budget_zero_disables_and_defaults_are_below_published_limits():
    r = Router({"groq": prov("groq")}, budgets={"groq": 100}, token_budgets={"groq": 0}, disabled=False)
    assert r.health()["groq"] == "disabled"
    assert DEFAULT_LLM_DAILY_TOKENS["groq"] < 200_000  # Groq lists 200K tokens/day for gpt-oss
    s = Settings(_env_file=None, llm_daily_token_budgets_json='{"gemini": 1000}')
    assert s.llm_daily_token_budgets["gemini"] == 1000
    assert s.llm_daily_token_budgets["groq"] == DEFAULT_LLM_DAILY_TOKENS["groq"]


# ---------------------------------------------------------------- history trimming


def test_trim_drops_oldest_history_first_and_keeps_the_question():
    msgs = [
        {"role": "system", "content": "S" * 40},
        {"role": "user", "content": "old " * 100},
        {"role": "assistant", "content": "reply " * 100},
        {"role": "user", "content": "the question"},
    ]
    out = trim_messages(msgs, budget_tokens=40)  # 160 characters
    assert out[0]["role"] == "system" and out[-1]["content"] == "the question"
    assert len(out) == 2
    assert trim_messages(msgs, 10_000) == msgs


# ---------------------------------------------------------------- bounded tool loop


@respx.mock
async def test_tool_loop_executes_tool_then_answers():
    route = respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[ok(None, [call("c1", "get_search_results")]), ok("Option 1 is fastest.")]
    )
    seen = []

    async def execute(name, args):
        seen.append((name, args))
        return {"options": [{"option": 1}]}

    r = Router({"groq": prov("groq")}, budgets={}, disabled=False)
    res = await r.complete_tools("answer_about_results", MSG, TOOL_SPECS, execute)
    assert res.text == "Option 1 is fastest." and res.tools_used == ["get_search_results"]
    assert seen == [("get_search_results", "{}")]
    second = body_of(route, 1)
    assert second["messages"][-2]["tool_calls"][0]["id"] == "c1"
    assert second["messages"][-1] == {
        "role": "tool",
        "tool_call_id": "c1",
        "content": '{"options": [{"option": 1}]}',
    }
    assert body_of(route, 0)["tool_choice"] == "auto" and body_of(route, 0)["tools"] == TOOL_SPECS


@respx.mock
async def test_tool_loop_is_bounded_and_falls_back_to_next_provider():
    g = respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=ok(None, [call("c", "get_search_results")])
    )
    respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("Here you go."))
    calls = []

    async def execute(name, args):
        calls.append(name)
        return {}

    r = Router({"groq": prov("groq"), "cloudflare": prov("cloudflare")}, budgets={}, disabled=False)
    res = await r.complete_tools("answer_about_results", MSG, TOOL_SPECS, execute, max_rounds=2)
    assert g.call_count == 3  # 2 tool rounds + 1 final round
    assert body_of(g, 2)["tool_choice"] == "none"
    assert res.provider == "cloudflare" and res.fallback_used
    assert r._circuit_open("groq")


@respx.mock
async def test_tool_calls_per_round_and_result_size_are_capped():
    many = [call(f"c{i}", "get_search_results") for i in range(MAX_TOOL_CALLS_PER_ROUND + 2)]
    route = respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[ok(None, many), ok("Done.")]
    )
    executed = []

    async def execute(name, args):
        executed.append(name)
        return {"blob": "x" * (MAX_TOOL_RESULT_CHARS * 2)}

    r = Router({"groq": prov("groq")}, budgets={}, disabled=False)
    await r.complete_tools("answer_about_results", MSG, TOOL_SPECS, execute)
    assert len(executed) == MAX_TOOL_CALLS_PER_ROUND
    tool_msgs = [m for m in body_of(route, 1)["messages"] if m["role"] == "tool"]
    assert len(tool_msgs) == len(many)  # every call id answered, extras with an error
    assert all(len(m["content"]) <= MAX_TOOL_RESULT_CHARS for m in tool_msgs)
    assert "too many tool calls" in tool_msgs[-1]["content"]


@respx.mock
async def test_tool_loop_counts_each_round_against_call_budget():
    respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[ok(None, [call("c1", "get_search_results")]), ok("Done.")]
    )

    async def execute(name, args):
        return {}

    r = Router({"groq": prov("groq")}, budget=MemoryBudget(), budgets={"groq": 1}, disabled=False)
    with pytest.raises(AllProvidersFailed) as e:
        await r.complete_tools("answer_about_results", MSG, TOOL_SPECS, execute)
    assert {"provider": "groq", "reason": "daily_budget"} in e.value.attempts


def test_results_questions_never_route_to_gemini():
    assert "gemini" not in chain_for(TASKS["answer_about_results"])
    assert TASKS["answer_about_results"].contains_user_text


# ---------------------------------------------------------------- read-only tools

T0 = datetime(2027, 1, 20, 0, 25, tzinfo=UTC)  # 05:55 IST


def leg(seq, frm, to, mode="TRAIN", price=(16200, 21900), label="ESTIMATED"):
    return SimpleNamespace(
        seq=seq,
        mode=mode,
        service_name="12002 Shatabdi",
        summary="Shatabdi · CC",
        from_city=frm,
        to_city=to,
        depart_at=T0,
        arrive_at=T0.replace(hour=3),
        duration_min=155,
        price=SimpleNamespace(min_minor=price[0], max_minor=price[1]),
        provenance=SimpleNamespace(
            price=SimpleNamespace(label=label), schedule=SimpleNamespace(label="STATIC")
        ),
        is_simulated=False,
        booking_mode="HANDOFF",
    )


def option(label, lo, hi, minutes, legs):
    return SimpleNamespace(
        label=label,
        cost=SimpleNamespace(min_minor=lo, max_minor=hi),
        duration_min=minutes,
        transfers=len(legs) - 1,
        risk_level="LOW",
        depart_at=T0,
        arrive_at=T0.replace(hour=3),
        legs=legs,
        provenance_summary="ESTIMATED",
        contains_simulated=False,
        reasons=[{"code": "FASTEST"}],
        connections=[],
    )


def ctx(options, retrieve=None):
    async def _retrieve(q):
        ctx_.queries.append(q)
        return [
            SimpleNamespace(id="p1", title="IRCTC refunds", heading_path="3AC", content="Refund rules...")
        ], False

    ctx_ = ResultsContext(
        db=None,
        ss=SimpleNamespace(is_demo=True),
        city_names={"city:delhi": "Delhi", "city:agra": "Agra"},
        lookup=lookup,
        retrieve=retrieve or _retrieve,
        options=options,
    )
    ctx_.queries = []
    return ctx_


OPTS = [
    option("recommended", 16200, 21900, 155, [leg(1, "city:delhi", "city:agra")]),
    option("cheapest", 9900, 9900, 330, [leg(1, "city:delhi", "city:agra", "BUS", (9900, 9900))]),
]


async def test_tools_return_session_results_with_provenance_and_reject_bad_args():
    c = ctx(OPTS)
    res = await c.execute("get_search_results", "{}")
    o1 = res["options"][0]
    assert o1["option"] == 1 and o1["price"] == "₹162–₹219" and o1["data_sources"] == "ESTIMATED"
    assert o1["departs"] == "Wed 20 Jan 05:55" and o1["route"] == ["Delhi", "Agra"] and res["is_demo"] is True
    d = await c.execute("get_option_detail", '{"option_number": 2}')
    assert d["legs"][0]["price_source"] == "ESTIMATED" and d["legs"][0]["times_source"] == "STATIC"
    assert "error" in await c.execute("get_option_detail", '{"option_number": 9}')
    assert "error" in await c.execute("get_option_detail", "not json")
    assert "error" in await c.execute("book_ticket", "{}")  # no write tools exist
    assert (await c.execute("lookup_location", '{"name": "Delhi"}'))["name"] == "Delhi"


async def test_policy_tool_scrubs_query_before_retrieval():
    c = ctx(OPTS)
    out = await c.execute("search_policies", '{"query": "refund for 9876543210 ticket"}')
    assert out["passages"][0]["id"] == "p1"
    assert "9876543210" not in c.queries[0] and "[PHONE]" in c.queries[0]


# ---------------------------------------------------------------- grounded results Q&A


def test_grounding_rejects_numbers_no_tool_returned():
    facts = json.dumps({"price": "₹162–₹219", "departs": "Wed 20 Jan 05:55"}, ensure_ascii=False)
    assert results_qa.grounded("Option 1 costs ₹162–₹219 and leaves at 05:55.", facts, 2)
    assert not results_qa.grounded("Option 1 costs ₹150.", facts, 2)
    assert not results_qa.grounded("It leaves at 06:10.", facts, 2)
    assert not results_qa.grounded("Option 5 is best.", facts, 2)
    assert results_qa.grounded("Rs 1,620 is not mentioned", '{"p": "₹1,620"}', 1)


def test_fallback_answer_uses_stored_facts():
    summary = ctx(OPTS).summary()
    assert results_qa.fallback_answer("tell me about option 2", summary).startswith(
        "Option 2 (cheapest): ₹99"
    )
    assert results_qa.fallback_answer("sabse sasta kaunsa hai?", summary).startswith("Option 2")
    assert results_qa.fallback_answer("which is fastest", summary).startswith("Option 1")
    assert "no results" in results_qa.fallback_answer("why?", [])


@respx.mock
async def test_results_answer_accepts_grounded_llm_text():
    respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[
            ok(None, [call("c1", "get_option_detail", '{"option_number": 1}')]),
            ok("Option 1 is the train at 05:55 for ₹162–₹219 (estimated)."),
        ]
    )
    r = Router({"groq": prov("groq")}, budgets={}, disabled=False)
    text, trace = await results_qa.answer(r, "why option 1?", [], ctx(OPTS), "2027-01-13")
    assert text.startswith("Option 1 is the train") and trace["tools"] == ["get_option_detail"]
    assert "fallback" not in trace


@respx.mock
async def test_results_answer_rejects_invented_price():
    respx.post("https://groq.test/v1/chat/completions").mock(
        side_effect=[ok(None, [call("c1", "get_search_results")]), ok("Option 1 costs only ₹75 today!")]
    )
    r = Router({"groq": prov("groq")}, budgets={}, disabled=False)
    text, trace = await results_qa.answer(r, "what does option 1 cost?", [], ctx(OPTS), "2027-01-13")
    assert trace["fallback"] == "ungrounded" and text.startswith("Option 1 (recommended): ₹162–₹219")


async def test_results_answer_without_results_or_llm_uses_template():
    r = Router({}, budgets={}, disabled=False)
    text, trace = await results_qa.answer(r, "why option 1?", [], ctx([]), "2027-01-13")
    assert "no results" in text and trace["fallback"] == "template"


# ---------------------------------------------------------------- conversation memory in the graph


@respx.mock
async def test_history_reaches_user_text_tasks_and_select_uses_results_qa():
    route = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok('{"intent": "select"}'))
    r = Router({"groq": prov("groq")}, budgets={}, disabled=False)
    asked = {}

    async def qa(question, history):
        asked["q"], asked["h"] = question, history
        return "Option 2 is cheaper.", {"task": "answer_about_results", "provider": "groq"}

    async def validate(cur, patch):
        return cur, [], [], False

    async def rag(q):
        return "", []

    g = planner_graph.build_graph(
        r, lookup=lookup, validate=validate, rag=rag, today=datetime(2027, 1, 13).date(), results_qa=qa
    )
    history = [
        {"role": "user", "content": "Delhi to Agra kal"},
        {"role": "assistant", "content": "Searching now."},
    ]
    out = await g.ainvoke({"last_user_text": "option 2 kyun sasta hai?", "history": history, "llm_trace": []})
    assert out["reply"] == "Option 2 is cheaper." and asked["h"] == history
    sent = body_of(route)["messages"]
    assert [m["content"] for m in sent[1:]] == [
        "Delhi to Agra kal",
        "Searching now.",
        "option 2 kyun sasta hai?",
    ]


def test_cloudflare_is_not_used_for_tool_tasks(monkeypatch):
    from app.agents.llm import providers as providers_mod
    from app.agents.llm.providers import build_providers

    s = Settings(_env_file=None, cloudflare_account_id="0" * 32, cloudflare_api_token="t", groq_api_key="g")
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    ps = build_providers()
    assert ps["cloudflare"].supports_tools is False and ps["groq"].supports_tools is True


def test_call_budget_override_disables_only_the_listed_provider():
    s = Settings(_env_file=None, dev_llm_daily_cap=100, llm_daily_budgets_json='{"groq": 0}')
    assert s.llm_daily_budgets == {"groq": 0, "cloudflare": 100, "gemini": 100, "openrouter": 100}
    r = Router(
        {"groq": prov("groq"), "cloudflare": prov("cloudflare")}, budgets=s.llm_daily_budgets, disabled=False
    )
    assert r.health() == {"groq": "disabled", "cloudflare": "ready"}
