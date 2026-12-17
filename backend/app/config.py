"""Settings (env vars §12.2, amended by DECISIONS D-001), feature flags, caps and budgets."""

from __future__ import annotations

import json
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Daily token caps (D-022). Groq lists 200K tokens/day for gpt-oss (console.groq.com/docs/rate-limits);
# Cloudflare's 10,000 Neurons/day is roughly 150K gpt-oss-120b tokens, and embeddings share it;
# Gemini's free limits are per project and shown only in AI Studio, so a conservative cap is used.
DEFAULT_LLM_DAILY_TOKENS: dict[str, int] = {
    "groq": 150_000,
    "cloudflare": 100_000,
    "gemini": 100_000,
    "openrouter": 50_000,
}

DEFAULT_LLM_MODELS: dict[str, dict[str, str]] = {
    # Checked against provider model pages on 2026-12-14/15 (D-018, D-021); a key test still needs
    # scripts/verify_llm_providers.py. LLM_MODELS_JSON overrides per provider (listed providers only).
    "groq": {"default": "openai/gpt-oss-120b", "small": "openai/gpt-oss-20b"},
    # gpt-oss-120b: function calling, 128K context; llama-3.1-8b was too weak for extraction (D-021).
    "cloudflare": {"default": "@cf/openai/gpt-oss-120b"},
    "gemini": {"default": "gemini-3.6-flash"},
    # No default (D-021): the previous :free model left OpenRouter's free list, and free models change without
    # notice. OpenRouter stays off until a model you have checked is set in LLM_MODELS_JSON.
    "openrouter": {},
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_version: str = "0.1.0"

    database_url: str | None = None
    database_url_direct: str | None = None
    test_database_url: str | None = None

    cors_origins: str = "http://localhost:3000"
    cors_origin_regex: str | None = None

    session_token_pepper: str = "dev-pepper-change-me"
    ip_hash_salt: str = "dev-salt-change-me"

    # Supabase (D-001)
    supabase_url: str | None = None
    supabase_jwt_secret: str | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_service_role_key: str | None = None

    # Flight providers
    ignav_api_key: str | None = None
    serpapi_api_key: str | None = None
    ignav_lifetime_cap: int = 900
    ignav_daily_cap: int = 30
    ignav_dev_cap: int = 50
    serpapi_monthly_cap: int = 200
    serpapi_hourly_cap: int = 40

    # Flight positions (D-027). Anonymous OpenSky access needs no credentials (400 credits/day); an API client
    # from the OpenSky account page raises it to 4,000. Each call costs 1-4 credits by bounding-box area.
    opensky_enabled: bool = True
    opensky_client_id: str | None = None
    opensky_client_secret: str | None = None
    opensky_daily_cap: int = 150

    # LLMs
    groq_api_key: str | None = None
    cloudflare_account_id: str | None = None
    cloudflare_api_token: str | None = None
    gemini_api_key: str | None = None
    openrouter_api_key: str | None = None
    llm_models_json: str | None = None
    llm_daily_budgets_json: str | None = None
    # Daily token caps per provider (input + output, D-022). Below each free tier's published daily limit;
    # a provider at 0 is disabled. Override with LLM_DAILY_TOKEN_BUDGETS_JSON (listed providers only).
    llm_daily_token_budgets_json: str | None = None
    dev_llm_daily_cap: int = 100
    llm_disabled: bool = False  # kill switch: every LLM task uses its deterministic fallback

    embedding_provider: str = "cloudflare"
    embedding_model: str = "@cf/baai/bge-base-en-v1.5"
    embedding_dim: int = 768

    demo_default: bool = True
    duffel_test_token: str | None = None

    # Limits (§13.1)
    rl_ip_per_minute: int = 120
    rl_locations_per_minute: int = 60
    rl_chat_per_10min: int = 20
    rl_chat_per_day: int = 80
    rl_search_per_10min: int = 10
    rl_search_ip_per_day: int = 40
    max_concurrent_searches: int = 3
    rl_booking_per_hour: int = 60
    rl_write_per_minute: int = 30
    rl_provider_per_minute: int = 20
    rl_policy_per_hour: int = 20

    search_budget_seconds: float = 20.0
    search_budget_segments: int = 40

    feature_flags: dict[str, bool] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _prod_requirements(self) -> Settings:
        if self.app_env == "production":
            missing = [
                n
                for n, v in [
                    ("DATABASE_URL", self.database_url),
                    ("SESSION_TOKEN_PEPPER", self.session_token_pepper != "dev-pepper-change-me"),
                    ("IP_HASH_SALT", self.ip_hash_salt != "dev-salt-change-me"),
                ]
                if not v
            ]
            if missing:
                raise ValueError(f"missing required production settings: {', '.join(missing)}")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_models(self) -> dict[str, dict[str, str]]:
        """Defaults, with each provider listed in LLM_MODELS_JSON replaced as a whole."""
        models = {k: dict(v) for k, v in DEFAULT_LLM_MODELS.items()}
        if self.llm_models_json:
            models.update(json.loads(self.llm_models_json))
        return models

    @property
    def llm_daily_token_budgets(self) -> dict[str, int]:
        budgets = dict(DEFAULT_LLM_DAILY_TOKENS)
        if self.llm_daily_token_budgets_json:
            budgets.update(json.loads(self.llm_daily_token_budgets_json))
        return budgets

    @property
    def llm_daily_budgets(self) -> dict[str, int]:
        """Per-provider override merged over DEV_LLM_DAILY_CAP: {"groq":0} disables only Groq (D-022; it used
        to replace the whole map, which left every unlisted provider at 0 calls)."""
        cap = self.dev_llm_daily_cap
        out = {"groq": cap, "cloudflare": cap, "gemini": cap, "openrouter": cap}
        if self.llm_daily_budgets_json:
            out.update(json.loads(self.llm_daily_budgets_json))
        return out

    @property
    def ignav_effective_lifetime_cap(self) -> int:
        return (
            self.ignav_lifetime_cap
            if self.is_production
            else min(self.ignav_lifetime_cap, self.ignav_dev_cap)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
