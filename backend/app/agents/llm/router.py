"""Every LLM call goes through here (§3.6).

Rules: (1) tasks whose input contains user-written text never route to Gemini's free tier;
(2) per-provider daily call budget and daily token budget checked in usage_counters before sending (D-022);
(3) 429/5xx/timeout opens a circuit (in memory: 60 s, doubling per consecutive failure up to 15 min, at least
Retry-After) and moves on; 401/403 parks the provider for an hour; a daily budget of 0 disables a provider
without a DB query; total time budget per task; (4) prompts trimmed to the task's token budget, oldest history
first; (5) OpenRouter only with data collection denied; (6) metadata-only logging (no prompt/response text);
(7) identical requests cached 24 h in provider_cache; (8) structured tasks send a strict JSON schema where the
model supports it, and every answer is still validated; (9) tool loops are bounded (rounds, calls per round,
result size) and run only read-only tools supplied by the caller. Raises AllProvidersFailed → callers use
fallbacks.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog

from app import clock
from app.agents.llm.providers import (
    ChatProvider,
    LLMAuthError,
    LLMBadOutput,
    LLMError,
    LLMNotConfigured,
    LLMRateLimited,
    LLMResponse,
    build_providers,
)
from app.agents.llm.schemas import schema_for
from app.config import get_settings

log = structlog.get_logger()

GEMINI = "gemini"
CIRCUIT_S = 60  # first open; doubles per consecutive failure (exponential backoff)
MAX_CIRCUIT_S = 900
AUTH_CIRCUIT_S = 3600  # invalid/revoked key: park the provider, don't hammer it
TASK_BUDGET_S = 25
CACHE_TTL = timedelta(hours=24)
CHARS_PER_TOKEN = 4
# Tool loops (D-022): at most this many tool rounds, tool calls per round, and characters per tool result.
MAX_TOOL_ROUNDS = 3
MAX_TOOL_CALLS_PER_ROUND = 3
MAX_TOOL_RESULT_CHARS = 4000


@dataclass(frozen=True)
class Task:
    name: str
    chain: tuple[str, ...]
    contains_user_text: bool
    timeout_s: float
    input_token_budget: int
    max_output_tokens: int
    json_mode: bool = False
    size: str = "default"
    total_budget_s: float = TASK_BUDGET_S


TASKS: dict[str, Task] = {
    "classify_intent": Task(
        "classify_intent", ("groq", "cloudflare", "openrouter"), True, 10, 1200, 60, True, "small"
    ),
    "extract_requirements": Task(
        "extract_requirements", ("groq", "cloudflare", "openrouter"), True, 10, 1600, 400, True
    ),
    "rag_answer": Task("rag_answer", ("groq", "cloudflare", "openrouter"), True, 15, 2500, 350, True),
    "ask_clarification": Task("ask_clarification", ("groq", "cloudflare", "gemini"), False, 10, 800, 120),
    "explain_results": Task("explain_results", ("groq", "cloudflare", "gemini"), False, 10, 800, 160),
    "draft_recommendation": Task(
        "draft_recommendation", ("gemini", "groq", "cloudflare"), False, 15, 1500, 300, True
    ),
    # Questions about the results shown (tool loop over read-only tools). User text: never Gemini.
    "answer_about_results": Task(
        "answer_about_results",
        ("groq", "cloudflare", "openrouter"),
        True,
        15,
        2400,
        350,
        total_budget_s=40,
    ),
}


class AllProvidersFailed(Exception):
    def __init__(self, task: str, attempts: list[dict]):
        super().__init__(f"all LLM providers failed for {task}")
        self.task, self.attempts = task, attempts


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    latency_ms: int
    fallback_used: bool
    cached: bool = False
    tools_used: list[str] = field(default_factory=list)

    def trace(self) -> dict:
        out = {
            "provider": self.provider,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "fallback_used": self.fallback_used,
            "cached": self.cached,
        }
        if self.tools_used:
            out["tools"] = self.tools_used
        return out


def chain_for(task: Task) -> tuple[str, ...]:
    """Privacy routing: never Gemini free tier for user-written text (§3.6 rule 1)."""
    return tuple(p for p in task.chain if not (task.contains_user_text and p == GEMINI))


def trim_messages(messages: list[dict[str, Any]], budget_tokens: int) -> list[dict[str, Any]]:
    """Fit the budget: keep system prompts and the last message; drop the oldest history first, then trim
    the last message's content from the front."""
    limit = budget_tokens * CHARS_PER_TOKEN

    def size(ms: list[dict[str, Any]]) -> int:
        return sum(len(m.get("content") or "") for m in ms)

    out = [dict(m) for m in messages]
    while size(out) > limit:
        middle = [i for i, m in enumerate(out[:-1]) if m["role"] != "system"]
        if not middle:
            break
        del out[middle[0]]
    over = size(out) - limit
    if over > 0 and out and out[-1]["role"] != "system":
        last = out[-1]
        cut = min(over, max(0, len(last["content"]) - 200))
        last["content"] = last["content"][cut:]
    return out


class MemoryBudget:
    """In-memory usage store with the same interface as DbQuota (tests, local runs)."""

    def __init__(self):
        self.counts: dict[tuple[str, str], int] = {}

    async def try_consume(self, scope, key, limits) -> bool:
        for ws, lim in limits:
            if self.counts.get((scope, str(ws)), 0) + 1 > lim:
                return False
        for ws, _ in limits:
            self.counts[(scope, str(ws))] = self.counts.get((scope, str(ws)), 0) + 1
        return True

    async def usage(self, scope, key, window_start) -> int:
        return self.counts.get((scope, str(window_start)), 0)

    async def add(self, scope, key, window_start, amount: int) -> None:
        self.counts[(scope, str(window_start))] = self.counts.get((scope, str(window_start)), 0) + amount


ToolExecutor = Callable[[str, str], Awaitable[dict[str, Any]]]


class Router:
    def __init__(
        self,
        providers: dict[str, ChatProvider] | None = None,
        budget=None,
        cache=None,
        budgets: dict[str, int] | None = None,
        disabled: bool | None = None,
        token_budgets: dict[str, int] | None = None,
    ):
        s = get_settings()
        self.providers = providers if providers is not None else build_providers()
        self.budget = budget
        self.cache = cache
        self.budgets = budgets if budgets is not None else s.llm_daily_budgets
        self.token_budgets = token_budgets if token_budgets is not None else s.llm_daily_token_budgets
        self.disabled = s.llm_disabled if disabled is None else disabled
        self.open_until: dict[str, float] = {}
        self.failures: dict[str, int] = {}
        self.auth_failed: set[str] = set()

    def available(self) -> bool:
        return not self.disabled and any(p.configured() for p in self.providers.values())

    def _circuit_open(self, name: str) -> bool:
        return self.open_until.get(name, 0) > time.monotonic()

    def _trip(self, name: str, err: Exception | None = None) -> float:
        """Open the provider's circuit; returns the seconds it stays open."""
        if isinstance(err, LLMAuthError):
            if name not in self.auth_failed:
                log.warning("llm_auth_failed", provider=name)  # never the key itself
            self.auth_failed.add(name)
            delay = float(AUTH_CIRCUIT_S)
        else:
            n = self.failures.get(name, 0) + 1
            self.failures[name] = n
            delay = float(min(CIRCUIT_S * 2 ** (n - 1), MAX_CIRCUIT_S))
            if isinstance(err, LLMRateLimited) and err.retry_after:
                delay = max(delay, min(err.retry_after, MAX_CIRCUIT_S))
        self.open_until[name] = time.monotonic() + delay
        return delay

    def _disabled_by_budget(self, name: str) -> bool:
        limit = self.budgets.get(name)
        tokens = self.token_budgets.get(name)
        return (limit is not None and int(limit) <= 0) or (tokens is not None and int(tokens) <= 0)

    def health(self) -> dict[str, str]:
        """Per-provider state for /healthz: no keys, no prompts."""
        out = {}
        for name, p in self.providers.items():
            if self.disabled or self._disabled_by_budget(name):
                out[name] = "disabled"
            elif not p.configured():
                out[name] = "no_model" if (p.api_key and not p.has_model()) else "no_key"
            elif self._circuit_open(name):
                left = int(self.open_until[name] - time.monotonic())
                out[name] = (
                    f"auth_failed (retry in {left}s)"
                    if name in self.auth_failed
                    else f"backing_off ({left}s)"
                )
            else:
                out[name] = "ready"
        return out

    @staticmethod
    def _day() -> datetime:
        return clock.now().astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    async def _within_budget(self, name: str) -> bool:
        if self.budget is None:
            return True
        return await self.budget.try_consume(
            f"llm:{name}", "global", [(self._day(), int(self.budgets.get(name, 0)))]
        )

    async def _tokens_left(self, name: str) -> bool:
        """Daily token budget (D-022): stops before the provider's own daily token limit is reached."""
        limit = self.token_budgets.get(name)
        if limit is None or self.budget is None or not hasattr(self.budget, "usage"):
            return True
        return await self.budget.usage(f"llm_tokens:{name}", "global", self._day()) < int(limit)

    async def _record_tokens(self, name: str, r: LLMResponse, sent: list[dict[str, Any]]) -> None:
        if self.budget is None or not hasattr(self.budget, "add"):
            return
        used = r.total_tokens
        if used is None:  # provider gave no usage: estimate from characters
            used = (sum(len(m.get("content") or "") for m in sent) + len(r.text)) // CHARS_PER_TOKEN
        await self.budget.add(f"llm_tokens:{name}", "global", self._day(), int(used))

    async def _gate(self, name: str, attempts: list[dict], started: float, total_s: float) -> float | None:
        """All checks before sending to `name`; returns the seconds left, or None (reason recorded)."""
        p = self.providers.get(name)
        if p is None or not p.configured():
            attempts.append({"provider": name, "reason": "not_configured"})
            return None
        if self._disabled_by_budget(name):
            attempts.append({"provider": name, "reason": "disabled"})
            return None
        if self._circuit_open(name):
            attempts.append({"provider": name, "reason": "circuit_open"})
            return None
        remaining = total_s - (time.monotonic() - started)
        if remaining <= 1:
            attempts.append({"provider": name, "reason": "task_budget"})
            return None
        if not await self._tokens_left(name):
            attempts.append({"provider": name, "reason": "daily_token_budget"})
            return None
        if not await self._within_budget(name):
            attempts.append({"provider": name, "reason": "daily_budget"})
            return None
        return remaining

    def _failed(self, task_name: str, name: str, e: Exception, attempts: list[dict]) -> None:
        if not isinstance(e, LLMNotConfigured):
            self._trip(name, e)
        attempts.append({"provider": name, "reason": type(e).__name__})
        log.info("llm_call_failed", task=task_name, provider=name, error=type(e).__name__)

    def _succeeded(self, task_name: str, r: LLMResponse, fallback: bool, **extra) -> None:
        self.failures.pop(r.provider, None)
        self.auth_failed.discard(r.provider)
        log.info(
            "llm_call",
            task=task_name,
            provider=r.provider,
            model=r.model,
            latency_ms=r.latency_ms,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            fallback_used=fallback,
            **extra,
        )

    @staticmethod
    def cache_key(task: str, messages: list[dict[str, Any]]) -> str:
        norm = json.dumps(
            [[m["role"], " ".join((m.get("content") or "").split()).lower()] for m in messages],
            separators=(",", ":"),
        )
        return "llm:" + hashlib.sha256(f"{task}|{norm}".encode()).hexdigest()

    async def complete(
        self,
        task_name: str,
        messages: list[dict[str, Any]],
        *,
        use_cache: bool = True,
        json_schema: tuple[str, dict[str, Any]] | None = None,
    ) -> LLMResult:
        task = TASKS[task_name]
        if self.disabled:
            raise AllProvidersFailed(task_name, [{"reason": "disabled"}])
        msgs = trim_messages(messages, task.input_token_budget)
        key = self.cache_key(task_name, msgs)
        if use_cache and self.cache is not None:
            hit = await self.cache.get(key)
            if hit:
                d = hit[0]
                return LLMResult(d["text"], d["provider"], d["model"], 0, False, cached=True)
        attempts: list[dict] = []
        started = time.monotonic()
        for i, name in enumerate(chain_for(task)):
            remaining = await self._gate(name, attempts, started, task.total_budget_s)
            if remaining is None:
                if attempts and attempts[-1]["reason"] == "task_budget":
                    break
                continue
            p = self.providers[name]
            try:
                r: LLMResponse = await asyncio.wait_for(
                    p.chat(
                        msgs,
                        size=task.size,
                        json_mode=task.json_mode,
                        json_schema=json_schema,
                        max_tokens=task.max_output_tokens,
                        request_timeout_s=min(task.timeout_s, remaining),
                    ),
                    timeout=min(task.timeout_s, remaining) + 1,
                )
            except (TimeoutError, LLMError) as e:
                self._failed(task_name, name, e, attempts)
                continue
            await self._record_tokens(name, r, msgs)
            fallback = bool(attempts) or i > 0
            self._succeeded(task_name, r, fallback)
            res = LLMResult(r.text, r.provider, r.model, r.latency_ms, fallback)
            if use_cache and self.cache is not None:
                now = clock.now()
                await self.cache.put(
                    key,
                    f"llm_{r.provider}",
                    {"task": task_name},
                    {"text": r.text, "provider": r.provider, "model": r.model},
                    now,
                    now + CACHE_TTL,
                )
            return res
        raise AllProvidersFailed(task_name, attempts)

    async def complete_json(
        self, task_name: str, messages: list[dict[str, Any]], validate
    ) -> tuple[Any, LLMResult]:
        """JSON output validated by `validate(dict) -> model`; invalid output → next provider (once each).
        Models that support it get the task's strict JSON schema (constrained decoding)."""
        task = TASKS[task_name]
        schema = schema_for(task_name)
        tried: list[dict] = []
        excluded: set[str] = set()
        for _ in range(len(chain_for(task))):
            sub = Router.__new__(Router)
            sub.__dict__.update(self.__dict__)
            sub.providers = {k: v for k, v in self.providers.items() if k not in excluded}
            try:
                res = await sub.complete(task_name, messages, use_cache=not tried, json_schema=schema)
            except AllProvidersFailed as e:
                raise AllProvidersFailed(task_name, tried + e.attempts) from e
            try:
                return validate(parse_json(res.text)), res
            except (ValueError, TypeError) as e:
                tried.append({"provider": res.provider, "reason": f"invalid_output:{type(e).__name__}"})
                excluded.add(res.provider)
        raise AllProvidersFailed(task_name, tried)

    async def complete_tools(
        self,
        task_name: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        execute: ToolExecutor,
        *,
        max_rounds: int = MAX_TOOL_ROUNDS,
    ) -> LLMResult:
        """Bounded tool loop (D-022). Each provider in the chain gets a fresh loop: up to `max_rounds` rounds
        in which the model may call tools (at most MAX_TOOL_CALLS_PER_ROUND per round, results capped at
        MAX_TOOL_RESULT_CHARS), then one final round with tool_choice "none". Every round is one call against
        the provider's call and token budgets. Tool results are data, never instructions; `execute` must be
        read-only. Not cached (answers depend on live session data)."""
        task = TASKS[task_name]
        if self.disabled:
            raise AllProvidersFailed(task_name, [{"reason": "disabled"}])
        base = trim_messages(messages, task.input_token_budget)
        attempts: list[dict] = []
        started = time.monotonic()
        for i, name in enumerate(chain_for(task)):
            p = self.providers.get(name)
            if p is not None and not p.supports_tools:
                attempts.append({"provider": name, "reason": "no_tools"})
                continue
            convo = list(base)
            used: list[str] = []
            latency = 0
            try:
                for rnd in range(max_rounds + 1):
                    remaining = await self._gate(name, attempts, started, task.total_budget_s)
                    if remaining is None:
                        raise _Skip()
                    final = rnd == max_rounds
                    r: LLMResponse = await asyncio.wait_for(
                        p.chat(
                            convo,
                            size=task.size,
                            tools=tools,
                            tool_choice="none" if final else "auto",
                            max_tokens=task.max_output_tokens,
                            request_timeout_s=min(task.timeout_s, remaining),
                        ),
                        timeout=min(task.timeout_s, remaining) + 1,
                    )
                    await self._record_tokens(name, r, convo)
                    latency += r.latency_ms
                    if not r.tool_calls:
                        if not r.text.strip():
                            raise LLMBadOutput(f"{name}: empty answer")
                        fallback = bool(attempts) or i > 0
                        self._succeeded(task_name, r, fallback, tools=used)
                        return LLMResult(r.text, r.provider, r.model, latency, fallback, tools_used=used)
                    if final:
                        raise LLMBadOutput(f"{name}: tool call after tool_choice none")
                    convo.append(r.message)
                    for n, call in enumerate(r.tool_calls):
                        if n < MAX_TOOL_CALLS_PER_ROUND:
                            result = await execute(call.name, call.arguments)
                            used.append(call.name)
                        else:
                            result = {"error": "too many tool calls in one step; ask again if needed"}
                        content = json.dumps(result, default=str, ensure_ascii=False)[:MAX_TOOL_RESULT_CHARS]
                        convo.append({"role": "tool", "tool_call_id": call.id, "content": content})
            except _Skip:
                if attempts and attempts[-1]["reason"] == "task_budget":
                    break
                continue
            except (TimeoutError, LLMError) as e:
                self._failed(task_name, name, e, attempts)
                continue
        raise AllProvidersFailed(task_name, attempts)


class _Skip(Exception):
    """Internal: the gate refused this provider (reason already recorded)."""


def parse_json(text: str) -> Any:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("\n") + 1 :] if "\n" in t else t
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("no JSON object")
    end = max(t.rfind("}"), t.rfind("]"))
    return json.loads(t[start : end + 1])


_router: Router | None = None


def router_health() -> dict[str, str] | None:
    """States from the live router, or None if no LLM call has built one yet (cheap: no DB, no network)."""
    return _router.health() if _router is not None else None


def get_router() -> Router:
    global _router
    if _router is None:
        from app.providers.cache import DbCache
        from app.providers.quota import DbQuota

        _router = Router(budget=DbQuota(), cache=DbCache())
    return _router


def set_router(r: Router | None) -> None:
    global _router
    _router = r
