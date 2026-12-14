"""Reasoning-model budgets and model defaults (D-021: F1, F2). Offline: respx mocks, no provider calls."""

import json

import httpx
import pytest
import respx

from app.agents.llm import providers as providers_mod
from app.agents.llm.providers import REASONING_HEADROOM_TOKENS, ChatProvider, build_providers
from app.agents.llm.router import TASKS, AllProvidersFailed, MemoryBudget, Router
from app.config import DEFAULT_LLM_MODELS, Settings

MSG = [{"role": "system", "content": "s"}, {"role": "user", "content": "kal Delhi se Mumbai"}]
SYSTEM_ONLY = [{"role": "system", "content": "s"}, {"role": "user", "content": "Write the question."}]


def ok(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def sent(route) -> dict:
    return json.loads(route.calls.last.request.content)


def offline_settings(**kw) -> Settings:
    # _env_file=None: never read the developer's real backend/.env in tests
    return Settings(_env_file=None, **kw)


def test_defaults_cloudflare_gpt_oss_and_no_openrouter_model():
    assert DEFAULT_LLM_MODELS["cloudflare"]["default"] == "@cf/openai/gpt-oss-120b"
    assert not DEFAULT_LLM_MODELS["openrouter"].get("default")
    assert "llama-3.3-70b-instruct:free" not in json.dumps(DEFAULT_LLM_MODELS)


def test_llm_models_json_overrides_per_provider_only():
    s = offline_settings(llm_models_json='{"openrouter": {"default": "vendor/model:free"}}')
    m = s.llm_models
    assert m["openrouter"] == {"default": "vendor/model:free"}
    assert m["groq"] == DEFAULT_LLM_MODELS["groq"]  # untouched providers keep their defaults
    assert m["cloudflare"]["default"] == "@cf/openai/gpt-oss-120b"
    s.llm_models["groq"]["default"] = "changed"  # the returned dict is a copy
    assert DEFAULT_LLM_MODELS["groq"]["default"] == "openai/gpt-oss-120b"


def test_openrouter_key_without_model_is_not_configured(monkeypatch):
    s = offline_settings(openrouter_api_key="sk-or-test", groq_api_key="gsk_test")
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    ps = build_providers()
    assert ps["groq"].configured()
    assert not ps["openrouter"].configured() and not ps["openrouter"].has_model()
    r = Router(ps, budgets={}, disabled=False)
    assert r.health()["openrouter"] == "no_model"
    assert r.health()["gemini"] == "no_key"


def test_openrouter_enabled_by_explicit_model(monkeypatch):
    s = offline_settings(
        openrouter_api_key="sk-or-test", llm_models_json='{"openrouter": {"default": "vendor/model:free"}}'
    )
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    p = build_providers()["openrouter"]
    assert p.configured() and p.model() == "vendor/model:free"
    assert p.extra_body == {"provider": {"data_collection": "deny"}}  # privacy flag unchanged


@respx.mock
async def test_router_skips_provider_without_model_and_never_calls_it():
    no_model = ChatProvider("groq", "https://groq.test/v1", "k", {})
    cf = ChatProvider("cloudflare", "https://cloudflare.test/v1", "k", {"default": "cf-m"})
    g = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("x"))
    c = respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("hello"))
    r = Router({"groq": no_model, "cloudflare": cf}, budgets={}, disabled=False)
    res = await r.complete("ask_clarification", SYSTEM_ONLY, use_cache=False)
    assert res.provider == "cloudflare" and g.call_count == 0 and c.call_count == 1


@respx.mock
async def test_groq_gpt_oss_gets_low_effort_and_headroom(monkeypatch):
    s = offline_settings(groq_api_key="gsk_test")
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    route = respx.post("https://api.groq.com/openai/v1/chat/completions").mock(
        return_value=ok('{"intent": "requirements"}')
    )
    r = Router(build_providers(), budget=MemoryBudget(), budgets={"groq": 5}, disabled=False)
    out, res = await r.complete_json("classify_intent", MSG, lambda d: d)
    body = sent(route)
    assert body["model"] == "openai/gpt-oss-20b"  # classify uses the small model
    assert body["reasoning_effort"] == "low" and body["include_reasoning"] is False
    assert body["max_tokens"] == TASKS["classify_intent"].max_output_tokens + REASONING_HEADROOM_TOKENS
    # Groq gpt-oss gets the task's strict schema (constrained decoding, D-022)
    rf = body["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True
    assert rf["json_schema"]["name"] == "classify_intent"
    assert "reasoning_format" not in body  # not supported for gpt-oss, and exclusive with include_reasoning
    assert out == {"intent": "requirements"} and res.provider == "groq"


@respx.mock
async def test_gemini_3_gets_low_effort_only_on_system_text_tasks(monkeypatch):
    s = offline_settings(gemini_api_key="AIza" + "x" * 35)
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    route = respx.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions").mock(
        return_value=ok("Which date would you like to travel?")
    )
    r = Router(build_providers(), budgets={}, disabled=False)
    res = await r.complete("ask_clarification", SYSTEM_ONLY, use_cache=False)
    body = sent(route)
    assert res.provider == "gemini" and body["model"] == "gemini-3.6-flash"
    assert body["reasoning_effort"] == "low" and "include_reasoning" not in body
    assert body["max_tokens"] == TASKS["ask_clarification"].max_output_tokens + REASONING_HEADROOM_TOKENS
    # privacy routing unchanged: a user-text task never reaches Gemini, even when it is the only provider
    route.reset()
    with pytest.raises(AllProvidersFailed):
        await r.complete("extract_requirements", MSG, use_cache=False)
    assert route.call_count == 0


@respx.mock
async def test_cloudflare_gpt_oss_gets_headroom_but_no_undocumented_fields(monkeypatch):
    s = offline_settings(cloudflare_account_id="0" * 32, cloudflare_api_token="cf-test")
    monkeypatch.setattr(providers_mod, "get_settings", lambda: s)
    route = respx.post(
        f"https://api.cloudflare.com/client/v4/accounts/{'0' * 32}/ai/v1/chat/completions"
    ).mock(return_value=ok("Here is why route 1 ranks first."))
    r = Router(build_providers(), budgets={}, disabled=False)
    await r.complete("explain_results", SYSTEM_ONLY, use_cache=False)
    body = sent(route)
    assert body["model"] == "@cf/openai/gpt-oss-120b"
    assert body["max_tokens"] == TASKS["explain_results"].max_output_tokens + REASONING_HEADROOM_TOKENS
    assert "reasoning_effort" not in body and "include_reasoning" not in body
    assert "response_format" not in body  # Cloudflare JSON mode stays off for this model


@respx.mock
async def test_non_reasoning_model_keeps_task_budget_and_plain_body():
    p = ChatProvider(
        "groq",
        "https://groq.test/v1",
        "k",
        {"default": "llama-3.3-70b-versatile"},
        reasoning_models=("openai/gpt-oss",),
        reasoning_body={"reasoning_effort": "low"},
    )
    route = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("hi"))
    await p.chat(MSG, max_tokens=120)
    body = sent(route)
    assert body["max_tokens"] == 120 and "reasoning_effort" not in body


@respx.mock
async def test_empty_answer_falls_back_to_next_provider():
    mk = lambda n: ChatProvider(n, f"https://{n}.test/v1", "k", {"default": f"{n}-m"})  # noqa: E731
    respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": "  "}, "finish_reason": "length"}]}
        )
    )
    respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("Which date?"))
    r = Router({"groq": mk("groq"), "cloudflare": mk("cloudflare")}, budgets={}, disabled=False)
    res = await r.complete("ask_clarification", SYSTEM_ONLY, use_cache=False)
    assert res.provider == "cloudflare" and res.fallback_used
    assert r._circuit_open("groq")


@respx.mock
async def test_null_content_from_reasoning_model_is_bad_output():
    mk = lambda n: ChatProvider(n, f"https://{n}.test/v1", "k", {"default": f"{n}-m"})  # noqa: E731
    respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": None, "reasoning": "..."}}]}
        )
    )
    r = Router({"groq": mk("groq")}, budgets={}, disabled=False)
    with pytest.raises(AllProvidersFailed) as e:
        await r.complete("ask_clarification", SYSTEM_ONLY, use_cache=False)
    assert e.value.attempts[0]["reason"] == "LLMBadOutput"
