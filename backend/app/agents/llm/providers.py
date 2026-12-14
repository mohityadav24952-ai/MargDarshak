"""OpenAI-compatible chat providers (§3.6) over httpx (respx-testable). No SDK wrappers.

Groq, Cloudflare Workers AI (OpenAI-compatible endpoint), Gemini (OpenAI-compatible endpoint) and
OpenRouter (:free models with data collection denied). A provider without credentials or without a model is
"not configured" and skipped by the router; nothing is faked.

Reasoning models (Groq/Cloudflare gpt-oss, Gemini 3+) think before answering, and the thinking may count against
max_tokens. For those models the answer budget gets REASONING_HEADROOM_TOKENS extra, and the provider's
documented effort setting is sent (D-021). An empty answer is a failure, so the router moves on.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import get_settings

# Extra output tokens for models that reason before answering. With effort "low" the thinking is usually a few
# hundred tokens; this is a ceiling, not a cost (only generated tokens count).
REASONING_HEADROOM_TOKENS = 1024


class LLMError(Exception):
    retryable = True


class LLMTimeout(LLMError):
    pass


class LLMRateLimited(LLMError):
    def __init__(self, msg: str = "", retry_after: float | None = None):
        super().__init__(msg)
        self.retry_after = retry_after


class LLMAuthError(LLMError):
    """401/403: missing, invalid or revoked key. Not retried; the router parks the provider."""

    retryable = False


class LLMServerError(LLMError):
    pass


class LLMBadOutput(LLMError):
    pass


class LLMNotConfigured(LLMError):
    retryable = False


class LLMSchemaRejected(LLMError):
    """400 on a strict json_schema request; the provider retries once without the schema."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text exactly as the model produced it (validated by the caller)


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    # The assistant message to append when continuing a tool loop (OpenAI shape).
    message: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int | None:
        if self.input_tokens is None and self.output_tokens is None:
            return None
        return (self.input_tokens or 0) + (self.output_tokens or 0)


@dataclass
class ChatProvider:
    name: str
    base_url: str | None
    api_key: str | None
    models: dict[str, str]
    extra_body: dict[str, Any] = field(default_factory=dict)
    extra_headers: dict[str, str] = field(default_factory=dict)
    supports_json_mode: bool = True
    # Model-id prefixes that reason before answering, and the body fields sent only to those models.
    reasoning_models: tuple[str, ...] = ()
    reasoning_body: dict[str, Any] = field(default_factory=dict)
    # Model-id prefixes that accept response_format json_schema with strict=true (constrained decoding).
    strict_schema_models: tuple[str, ...] = ()
    # Whether this provider is used for tool calling at all (OpenAI "tools" parameter).
    supports_tools: bool = True

    def has_model(self) -> bool:
        return bool(self.models.get("default"))

    def configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.has_model())

    def model(self, size: str = "default") -> str:
        return self.models.get(size) or self.models["default"]

    def is_reasoning(self, model: str) -> bool:
        return bool(self.reasoning_models) and model.startswith(self.reasoning_models)

    def supports_strict(self, model: str) -> bool:
        return bool(self.strict_schema_models) and model.startswith(self.strict_schema_models)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        size: str = "default",
        json_mode: bool = False,
        json_schema: tuple[str, dict[str, Any]] | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
        max_tokens: int = 400,
        temperature: float = 0.2,
        request_timeout_s: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> LLMResponse:
        """json_schema=(name, schema) is sent as strict structured output only to models that support it;
        other models fall back to json_object mode (if supported) and the caller validates either way."""
        if not self.configured():
            raise LLMNotConfigured(self.name)
        model = self.model(size)
        strict = json_schema is not None and self.supports_strict(model)
        try:
            return await self._post(
                model,
                messages,
                json_mode or json_schema is not None,
                json_schema if strict else None,
                tools,
                tool_choice,
                max_tokens,
                temperature,
                request_timeout_s,
                client,
            )
        except LLMSchemaRejected:
            # The provider refused the schema (400): retry once in plain JSON mode; validation still applies.
            return await self._post(
                model,
                messages,
                True,
                None,
                tools,
                tool_choice,
                max_tokens,
                temperature,
                request_timeout_s,
                client,
            )

    async def _post(
        self,
        model: str,
        messages: list[dict[str, Any]],
        json_mode: bool,
        json_schema: tuple[str, dict[str, Any]] | None,
        tools: list[dict[str, Any]] | None,
        tool_choice: str | None,
        max_tokens: int,
        temperature: float,
        request_timeout_s: float,
        client: httpx.AsyncClient | None,
    ) -> LLMResponse:
        reasoning = self.is_reasoning(model)
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens + (REASONING_HEADROOM_TOKENS if reasoning else 0),
            "temperature": temperature,
            **self.extra_body,
            **(self.reasoning_body if reasoning else {}),
        }
        if json_schema is not None:
            name, schema = json_schema
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": schema},
            }
        elif json_mode and self.supports_json_mode:
            body["response_format"] = {"type": "json_object"}
        if tools:
            body["tools"] = tools
            if tool_choice:
                body["tool_choice"] = tool_choice
        headers = {"Authorization": f"Bearer {self.api_key}", **self.extra_headers}
        t0 = time.monotonic()
        own = client is None
        client = client or httpx.AsyncClient(timeout=request_timeout_s)
        try:
            r = await client.post(
                f"{self.base_url.rstrip('/')}/chat/completions",
                json=body,
                headers=headers,
                timeout=request_timeout_s,
            )
        except httpx.TimeoutException as e:
            raise LLMTimeout(self.name) from e
        except httpx.TransportError as e:
            raise LLMServerError(f"{self.name}: {type(e).__name__}") from e
        finally:
            if own:
                await client.aclose()
        if r.status_code == 429:
            raise LLMRateLimited(self.name, retry_after=_retry_after(r.headers.get("retry-after")))
        if r.status_code in (401, 403):
            raise LLMAuthError(f"{self.name}: {r.status_code}")
        if r.status_code >= 500:
            raise LLMServerError(f"{self.name}: {r.status_code}")
        if r.status_code == 400 and json_schema is not None:
            raise LLMSchemaRejected(f"{self.name}: 400 with json_schema")
        if r.status_code >= 400:
            raise LLMError(f"{self.name}: {r.status_code}")
        try:
            data = r.json()
            msg = data["choices"][0]["message"]
            text = msg.get("content") or ""
            calls = [
                ToolCall(str(c["id"]), str(c["function"]["name"]), c["function"].get("arguments") or "{}")
                for c in (msg.get("tool_calls") or [])
                if c.get("type", "function") == "function"
            ]
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            raise LLMBadOutput(self.name) from e
        if not text.strip() and not calls:
            # e.g. a reasoning model that spent its whole budget thinking (finish_reason "length")
            raise LLMBadOutput(f"{self.name}: empty answer")
        usage = data.get("usage") or {}
        assistant: dict[str, Any] = {"role": "assistant", "content": text or None}
        if calls:
            assistant["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in calls
            ]
        return LLMResponse(
            text=text,
            provider=self.name,
            model=body["model"],
            latency_ms=int((time.monotonic() - t0) * 1000),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            tool_calls=calls,
            message=assistant,
        )


def _retry_after(value: str | None) -> float | None:
    """Seconds from a Retry-After header (numeric form only; HTTP-date form is ignored)."""
    try:
        return max(0.0, float(value)) if value else None
    except ValueError:
        return None


def build_providers() -> dict[str, ChatProvider]:
    s = get_settings()
    models = s.llm_models
    cf_base = (
        f"https://api.cloudflare.com/client/v4/accounts/{s.cloudflare_account_id}/ai/v1"
        if s.cloudflare_account_id
        else None
    )
    return {
        # Groq gpt-oss: reasoning_effort low|medium|high; include_reasoning=false drops the separate
        # message.reasoning field (console.groq.com/docs/reasoning).
        "groq": ChatProvider(
            "groq",
            "https://api.groq.com/openai/v1",
            s.groq_api_key,
            models.get("groq", {}),
            reasoning_models=("openai/gpt-oss",),
            reasoning_body={"reasoning_effort": "low", "include_reasoning": False},
            # Strict structured outputs (constrained decoding): gpt-oss-20b/120b (console.groq.com/docs/
            # structured-outputs). Not combined with tools on Groq, which this code never does.
            strict_schema_models=("openai/gpt-oss",),
        ),
        # Cloudflare gpt-oss reasons (default effort "medium"), but no request field for the effort is
        # documented, so only the output headroom is added.
        "cloudflare": ChatProvider(
            "cloudflare",
            cf_base,
            s.cloudflare_api_token,
            models.get("cloudflare", {}),
            supports_json_mode=False,
            reasoning_models=("@cf/openai/gpt-oss",),
            # Tool calling through the OpenAI-compatible endpoint was unreliable in the live check on
            # 2026-12-15 (a 400 on the round-trip, then an answer without calling the tool), so tool tasks
            # skip Cloudflare; they fall back to the deterministic answer (D-022).
            supports_tools=False,
        ),
        # Gemini 3+ cannot switch thinking off; reasoning_effort "low" keeps it short (OpenAI-compatible API).
        "gemini": ChatProvider(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai",
            s.gemini_api_key,
            models.get("gemini", {}),
            reasoning_models=("gemini-2.5", "gemini-3", "gemini-4"),
            reasoning_body={"reasoning_effort": "low"},
        ),
        "openrouter": ChatProvider(
            "openrouter",
            "https://openrouter.ai/api/v1",
            s.openrouter_api_key,
            models.get("openrouter", {}),
            extra_body={"provider": {"data_collection": "deny"}},
            extra_headers={"X-Title": "MargDarshak"},
        ),
    }
