"""Test fixtures: clock, DB schema per run on the Supabase test project (D-001), API client.

DB-backed tests are skipped unless TEST_DATABASE_URL is set. Each run creates schema t_<hex>, applies
migrations/sql/0001_initial.sql there and drops it at the end, so local and CI runs never collide.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
import pytest_asyncio

from app import clock

ROOT = Path(__file__).resolve().parents[1]
DDL = (ROOT / "migrations" / "sql" / "0001_initial.sql").read_text(encoding="utf-8")


def _test_db_url() -> str | None:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    try:
        from app.config import get_settings

        return get_settings().test_database_url
    except Exception:  # noqa: BLE001
        return None


requires_db = pytest.mark.skipif(
    _test_db_url() is None, reason="TEST_DATABASE_URL not set (Supabase test project)"
)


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
    from sqlalchemy import text

    from app.db import dispose_engine, make_engine, set_engine

    schema = f"t_{uuid.uuid4().hex[:10]}"
    admin = make_engine(url, pool_size=1, max_overflow=0)
    async with admin.begin() as conn:
        await conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        await conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        await conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
        await conn.exec_driver_sql(f"SET search_path TO {schema}, public, extensions")
        await conn.exec_driver_sql(DDL)
        await conn.exec_driver_sql(
            f"CREATE TABLE {schema}.alembic_version (version_num varchar(32) PRIMARY KEY)"
        )
        await conn.exec_driver_sql(f"INSERT INTO {schema}.alembic_version VALUES ('0001')")
    engine = make_engine(url, connect_args={"options": f"-csearch_path={schema},public,extensions"})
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
