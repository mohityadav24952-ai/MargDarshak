"""Offline config check: presence/shape only, never values, no network (scripts/check_config.py)."""

import base64
import json

import pytest

from app.config_check import ERROR, OK, WARN, check_postgres_url, run_checks

POOLER = "postgresql://postgres.abcdefghijklmnopqrst:s3cret-pass@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
SB_URL = "https://abcdefghijklmnopqrst.supabase.co"


def jwt(role: str) -> str:
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")  # noqa: E731
    return f"{b({'alg': 'HS256'})}.{b({'role': role, 'iss': 'supabase'})}.sig"


def levels(report, var):
    return {f.level for f in report.findings if f.var == var}


def test_missing_database_blocks_local_and_values_never_appear():
    r = run_checks({"GROQ_API_KEY": "gsk_" + "A" * 40}, {}, "local")
    assert not r.ok and ERROR in levels(r, "DATABASE_URL")
    text = " ".join(f.message for f in r.findings) + json.dumps(r.readiness)
    assert "gsk_" not in text


def test_minimal_local_config_is_ready():
    r = run_checks({"DATABASE_URL": POOLER}, {}, "local")
    assert r.ok, [f for f in r.errors]
    assert r.readiness["Database"] == "configured"
    assert "deterministic fallbacks" in r.readiness["AI chat/explanations"]


@pytest.mark.parametrize(
    ("url", "level", "words"),
    [
        (POOLER, OK, "session pooler"),
        (POOLER.replace(":5432", ":6543"), WARN, "transaction pooler"),
        (
            "postgresql://postgres:[YOUR-PASSWORD]@db.abcdefghijklmnopqrst.supabase.co:5432/postgres",
            ERROR,
            "placeholder",
        ),
        ("postgresql://postgres.ref:p@ss@aws-0-x.pooler.supabase.com:5432/postgres", ERROR, "percent-encode"),
        ("postgresql://postgres:pw@db.abcdefghijklmnopqrst.supabase.co:5432/postgres", WARN, "IPv6"),
        ("mysql://u:p@h/db", ERROR, "scheme"),
        ("postgresql://postgres.ref@aws-0-x.pooler.supabase.com:5432/postgres", ERROR, "missing password"),
    ],
)
def test_postgres_url_shapes(url, level, words):
    lvl, msg = check_postgres_url("DATABASE_URL", url, for_app=True)
    assert lvl == level and words in msg


def test_production_requires_secrets_and_real_cors():
    r = run_checks({"DATABASE_URL": POOLER, "APP_ENV": "production"}, {}, "production")
    for var in ("SESSION_TOKEN_PEPPER", "IP_HASH_SALT", "CORS_ORIGINS", "NEXT_PUBLIC_API_BASE_URL"):
        assert ERROR in levels(r, var), var
    good = {
        "DATABASE_URL": POOLER,
        "APP_ENV": "production",
        "SESSION_TOKEN_PEPPER": "p" * 40,
        "IP_HASH_SALT": "s" * 40,
        "CORS_ORIGINS": "https://margdarshak.vercel.app",
    }
    r = run_checks(good, {"NEXT_PUBLIC_API_BASE_URL": "https://margdarshak-api.onrender.com"}, "production")
    assert r.ok, r.errors


def test_cors_rejects_paths_and_trailing_slashes():
    r = run_checks({"DATABASE_URL": POOLER, "CORS_ORIGINS": "http://localhost:3000/"}, {}, "local")
    assert ERROR in levels(r, "CORS_ORIGINS")


def test_service_role_key_in_frontend_is_an_error():
    for key in (jwt("service_role"), "sb_secret_abc123"):
        r = run_checks(
            {"DATABASE_URL": POOLER},
            {"NEXT_PUBLIC_SUPABASE_URL": SB_URL, "NEXT_PUBLIC_SUPABASE_ANON_KEY": key},
        )
        assert ERROR in levels(r, "NEXT_PUBLIC_SUPABASE_ANON_KEY")
    for key in (jwt("anon"), "sb_publishable_abc123"):
        r = run_checks(
            {"DATABASE_URL": POOLER, "SUPABASE_URL": SB_URL},
            {"NEXT_PUBLIC_SUPABASE_URL": SB_URL, "NEXT_PUBLIC_SUPABASE_ANON_KEY": key},
        )
        assert levels(r, "NEXT_PUBLIC_SUPABASE_ANON_KEY") == {OK}


def test_anon_key_pasted_as_service_role_is_caught():
    r = run_checks({"DATABASE_URL": POOLER, "SUPABASE_SERVICE_ROLE_KEY": jwt("anon")}, {})
    assert ERROR in levels(r, "SUPABASE_SERVICE_ROLE_KEY")


def test_secrets_in_frontend_env_are_flagged():
    r = run_checks({"DATABASE_URL": POOLER}, {"NEXT_PUBLIC_GROQ_API_KEY": "x", "GEMINI_API_KEY": "y"})
    assert ERROR in levels(r, "NEXT_PUBLIC_GROQ_API_KEY")
    assert WARN in levels(r, "GEMINI_API_KEY")


def test_supabase_projects_must_match():
    other = "https://zzzzzzzzzzzzzzzzzzzz.supabase.co"
    r = run_checks(
        {"DATABASE_URL": POOLER, "SUPABASE_URL": SB_URL},
        {"NEXT_PUBLIC_SUPABASE_URL": other, "NEXT_PUBLIC_SUPABASE_ANON_KEY": jwt("anon")},
    )
    assert ERROR in levels(r, "NEXT_PUBLIC_SUPABASE_URL")


def test_test_db_must_differ_from_main_db():
    r = run_checks({"DATABASE_URL": POOLER, "TEST_DATABASE_URL": POOLER}, {})
    assert ERROR in levels(r, "TEST_DATABASE_URL")


def test_llm_json_settings_and_key_hints():
    r = run_checks(
        {
            "DATABASE_URL": POOLER,
            "LLM_DAILY_BUDGETS_JSON": '{"groq": 100, "gemini": 0, "grok": 5}',
            "LLM_MODELS_JSON": '{"groq": {"default": "m"}}',
            "GROQ_API_KEY": "not-a-groq-key",
            "GEMINI_API_KEY": "AIza" + "x" * 35,
            "CLOUDFLARE_ACCOUNT_ID": "0" * 32,
        },
        {},
    )
    assert WARN in levels(r, "LLM_DAILY_BUDGETS_JSON")  # unknown provider name
    assert ERROR not in levels(r, "LLM_MODELS_JSON")  # per-provider override: others keep defaults (D-021)
    assert WARN in levels(r, "GROQ_API_KEY")
    assert ERROR in levels(r, "CLOUDFLARE_API_TOKEN")  # account id without token
    assert "gemini" not in r.readiness["AI chat/explanations"]  # budget 0 = disabled
    bad = run_checks({"DATABASE_URL": POOLER, "LLM_DAILY_BUDGETS_JSON": "{groq: 1,}"}, {})
    assert ERROR in levels(bad, "LLM_DAILY_BUDGETS_JSON")


def test_embedding_dim_must_match_schema():
    r = run_checks({"DATABASE_URL": POOLER, "EMBEDDING_DIM": "1024"}, {})
    assert ERROR in levels(r, "EMBEDDING_DIM")


def test_no_network_used(monkeypatch):
    import socket

    def boom(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket.socket, "connect", boom)
    run_checks(
        {"DATABASE_URL": POOLER, "SUPABASE_URL": SB_URL, "GROQ_API_KEY": "gsk_" + "a" * 40},
        {"NEXT_PUBLIC_API_BASE_URL": "http://localhost:8000"},
    )


def test_openrouter_key_without_model_warns_and_is_not_ready():
    base = {"DATABASE_URL": POOLER, "OPENROUTER_API_KEY": "sk-or-v1-" + "a" * 40}
    r = run_checks(base, {})
    assert WARN in levels(r, "OPENROUTER_API_KEY")
    assert "openrouter" not in r.readiness["AI chat/explanations"]
    r2 = run_checks(base | {"LLM_MODELS_JSON": '{"openrouter": {"default": "vendor/model:free"}}'}, {})
    assert WARN not in levels(r2, "OPENROUTER_API_KEY")
    assert "openrouter" in r2.readiness["AI chat/explanations"]
    assert ERROR not in levels(r2, "LLM_MODELS_JSON")


def test_new_gemini_key_format_and_token_budget_checks():
    new_key = "AQ." + "Ab8RN6" * 8  # newer AI Studio format (dots, no AIza prefix)
    r = run_checks({"DATABASE_URL": POOLER, "GEMINI_API_KEY": new_key}, {})
    assert WARN not in levels(r, "GEMINI_API_KEY")
    assert WARN in levels(
        run_checks({"DATABASE_URL": POOLER, "GEMINI_API_KEY": "short key"}, {}), "GEMINI_API_KEY"
    )
    t = run_checks(
        {"DATABASE_URL": POOLER, "LLM_DAILY_TOKEN_BUDGETS_JSON": '{"groq": 999999, "cf": 1, "gemini": -1}'},
        {},
    )
    found = [f.message for f in t.findings if f.var == "LLM_DAILY_TOKEN_BUDGETS_JSON"]
    assert any("above the default cap" in m for m in found) and any("unknown provider" in m for m in found)
    assert ERROR in levels(t, "LLM_DAILY_TOKEN_BUDGETS_JSON")
