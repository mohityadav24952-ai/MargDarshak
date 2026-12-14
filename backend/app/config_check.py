"""Offline configuration check (no network, no quota, never prints values).

Inputs are plain dicts of env values (backend .env + process env, frontend .env.local). Each finding names a
variable and says what is wrong and what to do, never the value. Levels: ERROR (blocks the chosen target),
WARN (works, but probably not what you want), OK, INFO (optional and unset). Used by scripts/check_config.py.
"""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.config import DEFAULT_LLM_DAILY_TOKENS, DEFAULT_LLM_MODELS

ERROR, WARN, OK, INFO = "ERROR", "WARN", "OK", "INFO"
TARGETS = ("local", "production")
LLM_PROVIDERS = ("groq", "cloudflare", "gemini", "openrouter")
DEFAULT_PEPPER, DEFAULT_SALT = "dev-pepper-change-me", "dev-salt-change-me"
PLACEHOLDER = re.compile(
    r"^(?:<.*>|\[.*\]|x{3,}|\.\.\.|changeme|change-me|your[-_ ].*|todo|placeholder|none|null)$", re.I
)
SUPABASE_URL_RE = re.compile(r"^https://[a-z0-9]{20}\.supabase\.co/?$")
# Key-shape hints (warnings only: providers may change formats).
KEY_HINTS = {
    "GROQ_API_KEY": (re.compile(r"^gsk_[A-Za-z0-9]{20,}$"), "Groq keys normally start with gsk_"),
    "OPENROUTER_API_KEY": (
        re.compile(r"^sk-or-[A-Za-z0-9-]{20,}$"),
        "OpenRouter keys normally start with sk-or-",
    ),
    # Classic keys start with AIza; newer AI Studio keys use another format with dots (D-022), so only the
    # character set and length are checked.
    "GEMINI_API_KEY": (
        re.compile(r"^(AIza[0-9A-Za-z_-]{30,}|[0-9A-Za-z._-]{39,})$"),
        "AI Studio keys are 39+ characters of letters, digits, '.', '_' or '-'",
    ),
    "CLOUDFLARE_ACCOUNT_ID": (re.compile(r"^[0-9a-f]{32}$"), "the Account ID is 32 hex characters"),
}
SECRET_NAME = re.compile(r"(SECRET|SERVICE_ROLE|API_KEY|TOKEN|PASSWORD|PEPPER|SALT|DATABASE_URL)", re.I)


@dataclass
class Finding:
    level: str
    var: str
    message: str


@dataclass
class Report:
    target: str
    findings: list[Finding] = field(default_factory=list)
    readiness: dict[str, str] = field(default_factory=dict)

    def add(self, level: str, var: str, message: str) -> None:
        self.findings.append(Finding(level, var, message))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == ERROR]

    @property
    def ok(self) -> bool:
        return not self.errors


def _v(env: dict[str, str | None], name: str) -> str:
    return (env.get(name) or "").strip()


def _placeholder(v: str) -> bool:
    return bool(PLACEHOLDER.match(v)) or "[YOUR-PASSWORD]" in v.upper() or "<PASSWORD>" in v.upper()


def _jwt_role(token: str) -> str | None:
    """`role` claim of a legacy Supabase JWT key (payload only; signature irrelevant here)."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        pad = parts[1] + "=" * (-len(parts[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(pad)).get("role")
    except (ValueError, json.JSONDecodeError, AttributeError):
        return None


def check_postgres_url(var: str, v: str, *, for_app: bool) -> tuple[str, str]:
    if _placeholder(v):
        return ERROR, "still a placeholder: paste the full connection string with your real password"
    if v.count("@") > 1:
        return (
            ERROR,
            "the password contains '@' (or another reserved character) unencoded: percent-encode it (@ is %40)",
        )
    try:
        u = urlsplit(v)
        port = u.port
    except ValueError:
        return ERROR, "not a valid URL; if the password has : / ? # [ ] or @, percent-encode them"
    if u.scheme not in ("postgresql", "postgres", "postgresql+psycopg"):
        return ERROR, f"scheme must be postgresql:// (got {u.scheme or 'none'}://)"
    if not u.hostname or not u.username:
        return ERROR, "missing host or user"
    if not u.password:
        return ERROR, "missing password (copy the string from Supabase and replace [YOUR-PASSWORD])"
    host = u.hostname
    if host.endswith(".pooler.supabase.com"):
        if port == 6543:
            return WARN, "transaction pooler (port 6543): use the Session pooler string (port 5432), D-001"
        if not (u.username or "").startswith("postgres."):
            return WARN, "pooler user should look like postgres.<project-ref>"
        return OK, "Supabase session pooler (IPv4, port 5432)"
    if host.startswith("db.") and host.endswith(".supabase.co"):
        msg = "direct connection host (IPv6-only on free plans)"
        return (
            (WARN, f"{msg}: Render cannot reach it; use the Session pooler string")
            if for_app
            else (
                WARN,
                f"{msg}: works only if your network has IPv6; the Session pooler string is safer",
            )
        )
    if host in ("localhost", "127.0.0.1"):
        return WARN, "local Postgres: this project uses Supabase only (CLAUDE.md rule 10)"
    return OK, "set"


def check_http_url(v: str, *, https: bool) -> str | None:
    try:
        u = urlsplit(v)
    except ValueError:
        return "not a valid URL"
    if u.scheme not in ("http", "https") or not u.hostname:
        return "must be a full URL like https://example.com"
    if https and u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1"):
        return "must use https:// outside localhost"
    return None


def check_backend(env: dict[str, str | None], target: str, report: Report) -> None:
    prod = target == "production"
    add = report.add

    app_env = _v(env, "APP_ENV") or "development"
    if app_env not in ("development", "production", "test"):
        add(ERROR, "APP_ENV", "must be development, production or test")
    elif prod and app_env != "production":
        add(WARN, "APP_ENV", "set APP_ENV=production on Render")
    else:
        add(OK, "APP_ENV", app_env)

    # Database
    db = _v(env, "DATABASE_URL")
    if not db:
        add(
            ERROR,
            "DATABASE_URL",
            "missing: the API cannot start without the database (Supabase session pooler URL)",
        )
    else:
        add(
            check_postgres_url("DATABASE_URL", db, for_app=True)[0],
            "DATABASE_URL",
            check_postgres_url("DATABASE_URL", db, for_app=True)[1],
        )
    direct = _v(env, "DATABASE_URL_DIRECT")
    if direct:
        add(
            check_postgres_url("DATABASE_URL_DIRECT", direct, for_app=False)[0],
            "DATABASE_URL_DIRECT",
            check_postgres_url("DATABASE_URL_DIRECT", direct, for_app=False)[1],
        )
    elif not prod:
        add(
            WARN,
            "DATABASE_URL_DIRECT",
            "missing: migrations fall back to DATABASE_URL (fine if that is the session pooler)",
        )
    test_db = _v(env, "TEST_DATABASE_URL")
    if test_db:
        lvl, msg = check_postgres_url("TEST_DATABASE_URL", test_db, for_app=False)
        if db and test_db == db:
            lvl, msg = (
                ERROR,
                "same as DATABASE_URL: tests create and drop schemas; use the separate test project",
            )
        add(lvl, "TEST_DATABASE_URL", msg)
    elif not prod:
        add(INFO, "TEST_DATABASE_URL", "unset: integration/API tests are skipped (unit tests still run)")

    # Session security
    for name, default in (("SESSION_TOKEN_PEPPER", DEFAULT_PEPPER), ("IP_HASH_SALT", DEFAULT_SALT)):
        v = _v(env, name)
        if not v or v == default:
            add(
                ERROR if prod else INFO,
                name,
                "using the development default" + (": Render generates one (render.yaml)" if prod else ""),
            )
        elif len(v) < 32:
            add(ERROR if prod else WARN, name, "too short: use at least 32 random characters")
        else:
            add(OK, name, "set")

    cors = [o.strip() for o in _v(env, "CORS_ORIGINS").split(",") if o.strip()]
    bad = [
        o
        for o in cors
        if check_http_url(o, https=prod) or urlsplit(o).path not in ("", "/") or o.endswith("/")
    ]
    if bad:
        add(
            ERROR,
            "CORS_ORIGINS",
            f"{len(bad)} origin(s) malformed: scheme + host only, no path or trailing slash",
        )
    elif prod and (not cors or all("localhost" in o for o in cors)):
        add(ERROR, "CORS_ORIGINS", "set it to your Vercel URL, e.g. https://<project>.vercel.app")
    else:
        add(OK, "CORS_ORIGINS", f"{len(cors) or 1} origin(s)")
    rx = _v(env, "CORS_ORIGIN_REGEX")
    if rx:
        try:
            re.compile(rx)
            add(OK, "CORS_ORIGIN_REGEX", "valid pattern")
        except re.error:
            add(ERROR, "CORS_ORIGIN_REGEX", "not a valid regular expression")

    # Supabase Auth (optional: without it the backend issues its own session tokens)
    sb_url, jwt_secret = _v(env, "SUPABASE_URL"), _v(env, "SUPABASE_JWT_SECRET")
    if sb_url:
        if _placeholder(sb_url) or not SUPABASE_URL_RE.match(sb_url):
            add(
                ERROR if check_http_url(sb_url, https=True) else WARN,
                "SUPABASE_URL",
                "expected https://<20-character-project-ref>.supabase.co",
            )
        else:
            add(OK, "SUPABASE_URL", "set (JWTs verified via the project's JWKS)")
    else:
        add(
            WARN if prod else INFO,
            "SUPABASE_URL",
            "unset: Supabase anonymous sign-in is off; backend session tokens are used",
        )
    if jwt_secret:
        add(
            WARN if len(jwt_secret) < 32 else OK,
            "SUPABASE_JWT_SECRET",
            "looks too short" if len(jwt_secret) < 32 else "set (legacy HS256 fallback only)",
        )
    srk = _v(env, "SUPABASE_SERVICE_ROLE_KEY")
    if srk:
        role = _jwt_role(srk)
        if role == "anon" or srk.startswith("sb_publishable_"):
            add(
                ERROR,
                "SUPABASE_SERVICE_ROLE_KEY",
                "this is the public anon/publishable key, not the secret key",
            )
        else:
            add(
                INFO,
                "SUPABASE_SERVICE_ROLE_KEY",
                "set, but no current code path uses it: you may leave it empty",
            )

    # LLM providers
    if _v(env, "LLM_DISABLED").lower() in ("1", "true", "yes"):
        add(INFO, "LLM_DISABLED", "true: every AI feature uses its deterministic fallback")
    tokens = _json(env, "LLM_DAILY_TOKEN_BUDGETS_JSON", report, dict)
    if isinstance(tokens, dict):
        for k, val in tokens.items():
            if k not in LLM_PROVIDERS:
                add(WARN, "LLM_DAILY_TOKEN_BUDGETS_JSON", f"unknown provider '{k}'")
            elif not isinstance(val, int) or val < 0:
                add(
                    ERROR, "LLM_DAILY_TOKEN_BUDGETS_JSON", f"'{k}' must be a whole number ≥ 0 (0 disables it)"
                )
            elif val > DEFAULT_LLM_DAILY_TOKENS.get(k, 0):
                add(
                    WARN,
                    "LLM_DAILY_TOKEN_BUDGETS_JSON",
                    f"'{k}' is above the default cap ({DEFAULT_LLM_DAILY_TOKENS[k]:,}); check the provider's "
                    "free daily limit before raising it",
                )
    budgets = _json(env, "LLM_DAILY_BUDGETS_JSON", report, dict)
    if isinstance(budgets, dict):
        for k, val in budgets.items():
            if k not in LLM_PROVIDERS:
                add(
                    WARN,
                    "LLM_DAILY_BUDGETS_JSON",
                    f"unknown provider '{k}' (known: {', '.join(LLM_PROVIDERS)})",
                )
            elif not isinstance(val, int) or val < 0:
                add(ERROR, "LLM_DAILY_BUDGETS_JSON", f"'{k}' must be a whole number ≥ 0 (0 disables it)")
    models = _json(env, "LLM_MODELS_JSON", report, dict)
    if isinstance(models, dict):
        for k, val in models.items():
            if k not in LLM_PROVIDERS:
                add(WARN, "LLM_MODELS_JSON", f"unknown provider '{k}'")
            elif not (isinstance(val, dict) and isinstance(val.get("default"), str) and val["default"]):
                add(ERROR, "LLM_MODELS_JSON", f'\'{k}\' needs {{"default": "<model id>"}}')

    for name in (
        "GROQ_API_KEY",
        "GEMINI_API_KEY",
        "OPENROUTER_API_KEY",
        "CLOUDFLARE_ACCOUNT_ID",
        "CLOUDFLARE_API_TOKEN",
    ):
        v = _v(env, name)
        if not v:
            add(INFO, name, "unset (optional)")
        elif _placeholder(v):
            add(ERROR, name, "still a placeholder")
        elif name in KEY_HINTS and not KEY_HINTS[name][0].match(v):
            add(WARN, name, f"unexpected format: {KEY_HINTS[name][1]}; check for spaces or a partial copy")
        else:
            add(OK, name, "set (not tested: run scripts/verify_llm_providers.py to spend one test call)")
    if bool(_v(env, "CLOUDFLARE_ACCOUNT_ID")) != bool(_v(env, "CLOUDFLARE_API_TOKEN")):
        add(
            ERROR,
            "CLOUDFLARE_API_TOKEN",
            "Cloudflare needs both CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN",
        )
    dim = _v(env, "EMBEDDING_DIM")
    if dim and dim != "768":
        add(ERROR, "EMBEDDING_DIM", "must be 768: the policy_chunks.embedding column is vector(768)")

    # Flights (Live Mode only)
    for name in ("IGNAV_API_KEY", "SERPAPI_API_KEY"):
        v = _v(env, name)
        add(
            ERROR if v and _placeholder(v) else (OK if v else INFO),
            name,
            "still a placeholder"
            if v and _placeholder(v)
            else ("set (not tested)" if v else "unset: Live Mode shows flights as UNAVAILABLE/handoff"),
        )
    for name in (
        "IGNAV_DEV_CAP",
        "DEV_LLM_DAILY_CAP",
        "IGNAV_LIFETIME_CAP",
        "IGNAV_DAILY_CAP",
        "SERPAPI_MONTHLY_CAP",
    ):
        v = _v(env, name)
        if v and not v.isdigit():
            add(ERROR, name, "must be a whole number")

    # Effective models: defaults, with each provider listed in LLM_MODELS_JSON replaced (D-021).
    effective = {k: dict(v) for k, v in DEFAULT_LLM_MODELS.items()}
    if isinstance(models, dict):
        effective.update({k: v for k, v in models.items() if isinstance(v, dict)})
    no_model = {p for p in LLM_PROVIDERS if not effective.get(p, {}).get("default")}
    if _v(env, "OPENROUTER_API_KEY") and "openrouter" in no_model:
        add(
            WARN,
            "OPENROUTER_API_KEY",
            'set, but OpenRouter has no default model, so it stays off: add a checked ":free" model, e.g. '
            'LLM_MODELS_JSON={"openrouter":{"default":"<model id>:free"}}',
        )

    # Readiness summary (from presence/shape only)
    llm_ready = [
        p
        for p, keys in (
            ("groq", ["GROQ_API_KEY"]),
            ("cloudflare", ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"]),
            ("gemini", ["GEMINI_API_KEY"]),
            ("openrouter", ["OPENROUTER_API_KEY"]),
        )
        if all(_v(env, k) and not _placeholder(_v(env, k)) for k in keys)
        and not (isinstance(budgets, dict) and budgets.get(p) == 0)
        and p not in no_model
    ]
    r = report.readiness
    r["Database"] = (
        "configured"
        if db and not any(f.var == "DATABASE_URL" and f.level == ERROR for f in report.findings)
        else "NOT READY"
    )
    r["Demo Mode"] = "works without any API key (simulated buses/hotels/bookings, reference train data)"
    r["Supabase Auth"] = "configured (anonymous sign-in)" if sb_url else "off (backend session tokens)"
    r["AI chat/explanations"] = (
        f"configured: {', '.join(llm_ready)}" if llm_ready else "no provider: deterministic fallbacks only"
    )
    r["Policy assistant embeddings"] = (
        "configured (Cloudflare Workers AI)" if "cloudflare" in llm_ready else "off: full-text search only"
    )
    flights = [n for n in ("IGNAV_API_KEY", "SERPAPI_API_KEY") if _v(env, n)]
    r["Live flight search"] = (
        "configured: " + ", ".join(n.split("_")[0].title() for n in flights) if flights else "off"
    )


def check_frontend(env: dict[str, str | None], target: str, report: Report) -> None:
    prod = target == "production"
    add = report.add
    api = _v(env, "NEXT_PUBLIC_API_BASE_URL")
    if not api:
        add(
            ERROR if prod else INFO,
            "NEXT_PUBLIC_API_BASE_URL",
            "unset: defaults to http://localhost:8000" + (" (set your Render URL in Vercel)" if prod else ""),
        )
    else:
        err = check_http_url(api, https=prod)
        add(
            ERROR if err else (WARN if api.endswith("/") else OK),
            "NEXT_PUBLIC_API_BASE_URL",
            err or ("remove the trailing slash" if api.endswith("/") else "set"),
        )
    sb_url, anon = _v(env, "NEXT_PUBLIC_SUPABASE_URL"), _v(env, "NEXT_PUBLIC_SUPABASE_ANON_KEY")
    if anon:
        role = _jwt_role(anon)
        if role == "service_role" or anon.startswith("sb_secret_"):
            add(
                ERROR,
                "NEXT_PUBLIC_SUPABASE_ANON_KEY",
                "this is the SECRET service-role key: it would be public in the browser. Replace it with the anon/publishable key and rotate the secret key in Supabase",
            )
        elif role == "anon" or anon.startswith("sb_publishable_"):
            add(OK, "NEXT_PUBLIC_SUPABASE_ANON_KEY", "public anon/publishable key")
        else:
            add(
                WARN,
                "NEXT_PUBLIC_SUPABASE_ANON_KEY",
                "unrecognised format: expected sb_publishable_… or the legacy anon JWT",
            )
    if sb_url:
        add(
            OK if SUPABASE_URL_RE.match(sb_url) else WARN,
            "NEXT_PUBLIC_SUPABASE_URL",
            "set" if SUPABASE_URL_RE.match(sb_url) else "expected https://<project-ref>.supabase.co",
        )
    if bool(sb_url) != bool(anon):
        add(
            WARN,
            "NEXT_PUBLIC_SUPABASE_URL",
            "set both NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY, or neither",
        )
    for name in env:
        if (
            name.startswith("NEXT_PUBLIC_")
            and name
            not in ("NEXT_PUBLIC_API_BASE_URL", "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY")
            and SECRET_NAME.search(name[12:])
        ):
            add(ERROR, name, "NEXT_PUBLIC_ variables are shipped to every browser: never put a secret here")
        elif not name.startswith("NEXT_PUBLIC_") and SECRET_NAME.search(name):
            add(
                WARN,
                name,
                "backend secret in the frontend env file: it belongs in backend/.env (provider keys stay on the backend)",
            )


def check_consistency(backend: dict, frontend: dict, report: Report) -> None:
    b, f = _v(backend, "SUPABASE_URL").rstrip("/"), _v(frontend, "NEXT_PUBLIC_SUPABASE_URL").rstrip("/")
    if b and f and b != f:
        report.add(
            ERROR,
            "NEXT_PUBLIC_SUPABASE_URL",
            "differs from backend SUPABASE_URL: both must name the same project",
        )
    if f and not b:
        report.add(
            WARN,
            "SUPABASE_URL",
            "frontend signs in with Supabase but the backend has no SUPABASE_URL to verify the tokens",
        )


def run_checks(backend: dict, frontend: dict | None, target: str = "local") -> Report:
    if target not in TARGETS:
        raise ValueError(f"target must be one of {TARGETS}")
    report = Report(target)
    check_backend(backend, target, report)
    if frontend is not None:
        check_frontend(frontend, target, report)
        check_consistency(backend, frontend, report)
    return report


def _json(env: dict, name: str, report: Report, kind: type):
    v = _v(env, name)
    if not v:
        return None
    try:
        data = json.loads(v)
    except json.JSONDecodeError:
        report.add(ERROR, name, "not valid JSON (use double quotes, no trailing commas)")
        return None
    if not isinstance(data, kind):
        report.add(ERROR, name, "must be a JSON object")
        return None
    report.add(OK, name, "valid JSON")
    return data
