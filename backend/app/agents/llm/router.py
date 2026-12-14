"""Every LLM call goes through here (§3.6).

Rules: (1) tasks whose input contains user-written text never route to Gemini's free tier;
(2) per-provider daily budget checked in usage_counters before sending; (3) 429/5xx/timeout opens a circuit
(in memory: 60 s, doubling per consecutive failure up to 15 min, at least Retry-After) and moves on; 401/403
parks the provider for an hour; a daily budget of 0 disables a provider without a DB query; total budget 25 s per task; (4) prompts trimmed to the task's token budget;
(5) OpenRouter only with data collection denied; (6) metadata-only logging (no prompt/response text);
(7) identical requests cached 24 h in provider_cache. Raises AllProvidersFailed → callers use fallbacks.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog

from app import clock
from app.agents.llm.providers import (
    ChatProvider,
    LLMAuthError,
    LLMError,
    LLMNotConfigured,
    LLMRateLimited,
    LLMResponse,
    build_providers,
)
from app.config import get_settings

log = structlog.get_logger()

GEMINI = "gemini"
CIRCUIT_S = 60  # first open; doubles per consecutive failure (exponential backoff)
MAX_CIRCUIT_S = 900
AUTH_CIRCUIT_S = 3600  # invalid/revoked key: park the provider, don't hammer it
TASK_BUDGET_S = 25
CACHE_TTL = timedelta(hours=24)
CHARS_PER_TOKEN = 4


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


TASKS: dict[str, Task] = {
    "classify_intent": Task(
        "classify_intent", ("groq", "cloudflare", "openrouter"), True, 10, 1200, 60, True, "small"
    ),
    "extract_requirements": Task(
        "extract_requirements", ("groq", "cloudflare", "openrouter"), True, 10, 1200, 400, True
    ),
    "rag_answer": Task("rag_answer", ("groq", "cloudflare", "openrouter"), True, 15, 2500, 350, True),
    "ask_clarification": Task("ask_clarification", ("groq", "cloudflare", "gemini"), False, 10, 800, 120),
    "explain_results": Task("explain_results", ("groq", "cloudflare", "gemini"), False, 10, 800, 160),
    "draft_recommendation": Task(
        "draft_recommendation", ("gemini", "groq", "cloudflare"), False, 15, 1500, 300, True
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

    def trace(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "fallback_used": self.fallback_used,
            "cached": self.cached,
        }


def chain_for(task: Task) -> tuple[str, ...]:
    """Privacy routing: never Gemini free tier for user-written text (§3.6 rule 1)."""
    return tuple(p for p in task.chain if not (task.contains_user_text and p == GEMINI))


def trim_messages(messages: list[dict[str, str]], budget_tokens: int) -> list[dict[str, str]]:
    """Keep the system prompt; trim the last (user) content from the front until within budget."""
    limit = budget_tokens * CHARS_PER_TOKEN
    total = sum(len(m["content"]) for m in messages)
    if total <= limit:
        return messages
    out = [dict(m) for m in messages]
    over = total - limit
    for m in reversed(out):
        if m["role"] == "system" or over <= 0:
            continue
        cut = min(over, max(0, len(m["content"]) - 200))
        m["content"] = m["content"][cut:]
        over -= cut
    return out


class MemoryBudget:
    def __init__(self):
        self.counts: dict[tuple[str, str], int] = {}

    async def try_consume(self, scope, key, limits) -> bool:
        for ws, lim in limits:
            if self.counts.get((scope, str(ws)), 0) + 1 > lim:
                return False
        for ws, _ in limits:
            self.counts[(scope, str(ws))] = self.counts.get((scope, str(ws)), 0) + 1
        return True


class Router:
    def __init__(
        self,
        providers: dict[str, ChatProvider] | None = None,
        budget=None,
        cache=None,
        budgets: dict[str, int] | None = None,
        disabled: bool | None = None,
    ):
        self.providers = providers if providers is not None else build_providers()
        self.budget = budget
        self.cache = cache
        self.budgets = budgets if budgets is not None else get_settings().llm_daily_budgets
        self.disabled = get_settings().llm_disabled if disabled is None else disabled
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
        return limit is not None and int(limit) <= 0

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

    async def _within_budget(self, name: str) -> bool:
        if self.budget is None:
            return True
        day = clock.now().astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        return await self.budget.try_consume(f"llm:{name}", "global", [(day, int(self.budgets.get(name, 0)))])

    @staticmethod
    def cache_key(task: str, messages: list[dict[str, str]]) -> str:
        norm = json.dumps(
            [[m["role"], " ".join(m["content"].split()).lower()] for m in messages], separators=(",", ":")
        )
        return "llm:" + hashlib.sha256(f"{task}|{norm}".encode()).hexdigest()

    async def complete(
        self, task_name: str, messages: list[dict[str, str]], *, use_cache: bool = True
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
            p = self.providers.get(name)
            if p is None or not p.configured():
                attempts.append({"provider": name, "reason": "not_configured"})
                continue
            if self._disabled_by_budget(name):
                attempts.append({"provider": name, "reason": "disabled"})
                continue
            if self._circuit_open(name):
                attempts.append({"provider": name, "reason": "circuit_open"})
                continue
            remaining = TASK_BUDGET_S - (time.monotonic() - started)
            if remaining <= 1:
                attempts.append({"provider": name, "reason": "task_budget"})
                break
            if not await self._within_budget(name):
                attempts.append({"provider": name, "reason": "daily_budget"})
                continue
            try:
                r: LLMResponse = await asyncio.wait_for(
                    p.chat(
                        msgs,
                        size=task.size,
                        json_mode=task.json_mode,
                        max_tokens=task.max_output_tokens,
                        request_timeout_s=min(task.timeout_s, remaining),
                    ),
                    timeout=min(task.timeout_s, remaining) + 1,
                )
            except (TimeoutError, LLMError) as e:
                if not isinstance(e, LLMNotConfigured):
                    self._trip(name, e)
                attempts.append({"provider": name, "reason": type(e).__name__})
                log.info("llm_call_failed", task=task_name, provider=name, error=type(e).__name__)
                continue
            self.failures.pop(name, None)
            self.auth_failed.discard(name)
            fallback = bool(attempts) or i > 0
            log.info(
                "llm_call",
                task=task_name,
                provider=r.provider,
                model=r.model,
                latency_ms=r.latency_ms,
                input_tokens=r.input_tokens,
                output_tokens=r.output_tokens,
                fallback_used=fallback,
            )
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
        self, task_name: str, messages: list[dict[str, str]], validate
    ) -> tuple[Any, LLMResult]:
        """JSON output validated by `validate(dict) -> model`; invalid output → next provider (once each)."""
        task = TASKS[task_name]
        tried: list[dict] = []
        excluded: set[str] = set()
        for _ in range(len(chain_for(task))):
            sub = Router.__new__(Router)
            sub.__dict__.update(self.__dict__)
            sub.providers = {k: v for k, v in self.providers.items() if k not in excluded}
            try:
                res = await sub.complete(task_name, messages, use_cache=not tried)
            except AllProvidersFailed as e:
                raise AllProvidersFailed(task_name, tried + e.attempts) from e
            try:
                return validate(parse_json(res.text)), res
            except (ValueError, TypeError) as e:
                tried.append({"provider": res.provider, "reason": f"invalid_output:{type(e).__name__}"})
                excluded.add(res.provider)
        raise AllProvidersFailed(task_name, tried)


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


_ = datetime
