"""LLM router: privacy routing, fallback chain, circuit breaker, budgets, cache, JSON validation (§3.6)."""

import httpx
import pytest
import respx

from app.agents.llm.providers import ChatProvider
from app.agents.llm.router import TASKS, AllProvidersFailed, MemoryBudget, Router, chain_for, trim_messages
from app.providers.stores import MemoryCache


def providers():
    mk = lambda n: ChatProvider(n, f"https://{n}.test/v1", "k", {"default": f"{n}-m", "small": f"{n}-s"})  # noqa: E731
    return {n: mk(n) for n in ("groq", "cloudflare", "gemini", "openrouter")}


def ok(text):
    return httpx.Response(
        200, json={"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 5}}
    )


MSG = [{"role": "system", "content": "s"}, {"role": "user", "content": "kal Delhi se Mumbai"}]


def test_user_text_tasks_never_route_to_gemini():
    for t in TASKS.values():
        if t.contains_user_text:
            assert "gemini" not in chain_for(t), t.name
    assert "gemini" in chain_for(TASKS["draft_recommendation"])


@respx.mock
async def test_falls_back_on_429_and_opens_circuit():
    respx.post("https://groq.test/v1/chat/completions").mock(return_value=httpx.Response(429))
    cf = respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("hello"))
    r = Router(
        providers(),
        budget=MemoryBudget(),
        budgets={"groq": 10, "cloudflare": 10, "openrouter": 10},
        disabled=False,
    )
    res = await r.complete("ask_clarification", MSG, use_cache=False)
    assert res.provider == "cloudflare" and res.fallback_used
    assert r._circuit_open("groq")
    await r.complete("ask_clarification", MSG, use_cache=False)
    assert respx.calls.call_count == 3  # groq skipped while its circuit is open
    assert cf.call_count == 2


@respx.mock
async def test_all_fail_raises_and_gemini_not_called_for_user_text():
    for n in ("groq", "cloudflare", "openrouter"):
        respx.post(f"https://{n}.test/v1/chat/completions").mock(return_value=httpx.Response(503))
    gem = respx.post("https://gemini.test/v1/chat/completions").mock(return_value=ok("{}"))
    r = Router(providers(), budgets={}, disabled=False)
    with pytest.raises(AllProvidersFailed):
        await r.complete("extract_requirements", MSG, use_cache=False)
    assert gem.call_count == 0


@respx.mock
async def test_daily_budget_skips_provider():
    respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("x"))
    groq = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("x"))
    r = Router(providers(), budget=MemoryBudget(), budgets={"groq": 0, "cloudflare": 5}, disabled=False)
    res = await r.complete("explain_results", MSG, use_cache=False)
    assert res.provider == "cloudflare" and groq.call_count == 0


@respx.mock
async def test_identical_requests_are_cached():
    route = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("cached answer"))
    r = Router(providers(), cache=MemoryCache(), budgets={}, disabled=False)
    a = await r.complete("explain_results", MSG)
    b = await r.complete(
        "explain_results",
        [{"role": "system", "content": "s"}, {"role": "user", "content": "KAL  delhi se mumbai"}],
    )
    assert a.text == b.text == "cached answer" and b.cached and route.call_count == 1


@respx.mock
async def test_invalid_json_moves_to_next_provider():
    respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("not json at all"))
    respx.post("https://cloudflare.test/v1/chat/completions").mock(
        return_value=ok('```json\n{"intent": "policy"}\n```')
    )
    r = Router(providers(), budgets={}, disabled=False)
    out, res = await r.complete_json("classify_intent", MSG, lambda d: d["intent"])
    assert out == "policy" and res.provider == "cloudflare"


async def test_disabled_and_unconfigured():
    r = Router({"groq": ChatProvider("groq", None, None, {"default": "m"})}, budgets={}, disabled=False)
    assert not r.available()
    with pytest.raises(AllProvidersFailed):
        await r.complete("explain_results", MSG)
    r2 = Router(providers(), budgets={}, disabled=True)
    assert not r2.available()


def test_trim_keeps_system_prompt_and_budget():
    msgs = [{"role": "system", "content": "S" * 100}, {"role": "user", "content": "u" * 10_000}]
    out = trim_messages(msgs, 1200)
    assert out[0]["content"] == "S" * 100
    assert sum(len(m["content"]) for m in out) <= 1200 * 4 + 200


@respx.mock
async def test_openrouter_denies_data_collection():
    from app.agents.llm.providers import build_providers

    p = build_providers()["openrouter"]
    assert p.extra_body == {"provider": {"data_collection": "deny"}}


@respx.mock
async def test_invalid_key_parks_provider_and_is_reported():
    respx.post("https://groq.test/v1/chat/completions").mock(return_value=httpx.Response(401))
    respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("hi"))
    r = Router(providers(), budgets={}, disabled=False)
    res = await r.complete("ask_clarification", MSG, use_cache=False)
    assert res.provider == "cloudflare"
    assert r.open_until["groq"] - __import__("time").monotonic() > 3000  # an hour, not 60 s
    assert r.health()["groq"].startswith("auth_failed")
    assert r.health()["cloudflare"] == "ready"


async def test_backoff_doubles_and_honours_retry_after():
    from app.agents.llm.providers import LLMRateLimited, LLMServerError
    from app.agents.llm.router import MAX_CIRCUIT_S

    r = Router(providers(), budgets={}, disabled=False)
    assert [r._trip("groq", LLMServerError("x")) for _ in range(3)] == [60, 120, 240]
    for _ in range(10):
        d = r._trip("groq", LLMServerError("x"))
    assert d == MAX_CIRCUIT_S
    assert r._trip("openrouter", LLMRateLimited("x", retry_after=300)) == 300


@respx.mock
async def test_success_resets_backoff():
    respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("hi"))
    r = Router(providers(), budgets={}, disabled=False)
    r.failures["groq"] = 4
    await r.complete("ask_clarification", MSG, use_cache=False)
    assert "groq" not in r.failures


@respx.mock
async def test_zero_budget_disables_provider_without_calling_it():
    groq = respx.post("https://groq.test/v1/chat/completions").mock(return_value=ok("hi"))
    respx.post("https://cloudflare.test/v1/chat/completions").mock(return_value=ok("cf"))
    r = Router(providers(), budgets={"groq": 0}, disabled=False)
    res = await r.complete("ask_clarification", MSG, use_cache=False)
    assert res.provider == "cloudflare" and groq.call_count == 0
    assert r.health()["groq"] == "disabled"


def test_retry_after_parsing():
    from app.agents.llm.providers import _retry_after

    assert _retry_after("12") == 12 and _retry_after(None) is None
    assert _retry_after("Wed, 21 Oct 2026 07:28:00 GMT") is None
