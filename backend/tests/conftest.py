"""Test fixtures: clock, DB schema per run on the Supabase test project (D-001), API client.

DB-backed tests are skipped unless TEST_DATABASE_URL is set. Each run creates schema t_<hex>, applies
migrations/sql/*.sql there and drops it at the end, so local and CI runs never collide.
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path

# Tests never call real providers or spend free quota (CLAUDE.md rule 10, D-022). The developer's backend/.env
# holds real keys, so every provider credential is blanked here, before app settings are first loaded;
# environment variables take precedence over the .env file. Tests that need a provider build their own with
# respx-mocked URLs. TEST_DATABASE_URL is deliberately left alone.
PROVIDER_SECRETS = (
    "GROQ_API_KEY",
    "CLOUDFLARE_ACCOUNT_ID",
    "CLOUDFLARE_API_TOKEN",
    "GEMINI_API_KEY",
    "OPENROUTER_API_KEY",
    "IGNAV_API_KEY",
    "SERPAPI_API_KEY",
    "DUFFEL_TEST_TOKEN",
)
for _name in PROVIDER_SECRETS:
    os.environ[_name] = ""

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402

from app import clock  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# Every raw-SQL migration in order (0001_initial.sql, 0002_heritage_sites.sql, ...); the schema is stamped
# with the newest revision so /readyz sees the head it expects.
MIGRATIONS = sorted((ROOT / "migrations" / "sql").glob("[0-9][0-9][0-9][0-9]_*.sql"))
HEAD = MIGRATIONS[-1].name[:4]


def _test_db_url() -> str | None:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    try:
        from app.config import get_settings

        return get_settings().test_database_url or None
    except Exception:  # noqa: BLE001
        return None


requires_db = pytest.mark.skipif(
    _test_db_url() is None, reason="TEST_DATABASE_URL not set (Supabase test project)"
)


if sys.platform == "win32":
    # psycopg async cannot use Windows' default ProactorEventLoop (D-020). Defined on Windows only, so
    # Linux/CI keep pytest-asyncio's default loop.
    def pytest_asyncio_loop_factories(config, item):
        return {"selector": asyncio.SelectorEventLoop}


@pytest.fixture(autouse=True)
def _reset_clock():
    clock.reset()
    yield
    clock.reset()


@pytest.fixture(autouse=True)
def _reset_buckets():
    from app.security.rate_limit import reset_buckets

    reset_buckets()
    yield


@pytest_asyncio.fixture(scope="session")
async def db_engine():
    url = _test_db_url()
    if url is None:
        pytest.skip("TEST_DATABASE_URL not set")
    from sqlalchemy import event, text

    from app.db import dispose_engine, make_engine, set_engine

    schema = f"t_{uuid.uuid4().hex[:10]}"
    admin = make_engine(url, pool_size=1, max_overflow=0)
    async with admin.begin() as conn:
        await conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        await conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        await conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
        await conn.exec_driver_sql(f"SET search_path TO {schema}, public, extensions")
        # Driver connection, no parameters: psycopg leaves %I in format() alone (D-020).
        raw = (await conn.get_raw_connection()).driver_connection
        for sql in MIGRATIONS:
            await raw.execute(sql.read_text(encoding="utf-8"))
        await conn.exec_driver_sql(
            f"CREATE TABLE {schema}.alembic_version (version_num varchar(32) PRIMARY KEY)"
        )
        await conn.exec_driver_sql(f"INSERT INTO {schema}.alembic_version VALUES ('{HEAD}')")
    engine = make_engine(url)

    # Supabase's pooler (Supavisor) ignores the startup "options" parameter, so the search_path is set on
    # every new connection instead (session pooler: it persists for the connection's life; D-022).
    @event.listens_for(engine.sync_engine, "connect", insert=True)
    def _search_path(dbapi_conn, _record):
        autocommit = dbapi_conn.autocommit
        dbapi_conn.autocommit = True
        cur = dbapi_conn.cursor()
        cur.execute(f"SET SESSION search_path TO {schema}, public, extensions")
        cur.close()
        dbapi_conn.autocommit = autocommit

    set_engine(engine)
    yield engine
    await dispose_engine()
    async with admin.begin() as conn:
        await conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
    await admin.dispose()


@pytest_asyncio.fixture(scope="session")
async def seeded(db_engine):
    """Reference data: seed cities/bus points/demo stations + providers mirror."""
    from tests.helpers import seed_reference

    await seed_reference()
    return True


@pytest_asyncio.fixture
async def db(db_engine):
    from app.db import session_factory

    async with session_factory()() as s:
        yield s


@pytest_asyncio.fixture
async def client(db_engine):
    import httpx

    from app.main import create_app

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def session_headers(client):
    r = await client.post("/api/v1/sessions", headers={"Idempotency-Key": uuid.uuid4().hex})
    assert r.status_code == 201, r.text
    return {"X-Session-Token": r.json()["token"]}
