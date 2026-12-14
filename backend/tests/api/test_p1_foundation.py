"""P1 API tests: sessions, mode switch, idempotency, ownership skeleton, locations, RLS lockdown (D-001)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app.api.routes.health import HEAD_REVISION
from tests.conftest import requires_db

pytestmark = requires_db


def ik() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


async def test_healthz_no_db(client):
    r = await client.get("/api/v1/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert "X-Request-ID" in r.headers


async def test_readyz_reports_migration(client):
    r = await client.get("/api/v1/readyz")
    assert r.json()["migration"] == HEAD_REVISION


async def test_session_create_requires_idempotency_key(client):
    r = await client.post("/api/v1/sessions")
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_session_demo_default_and_switch(client, session_headers):
    me = await client.get("/api/v1/sessions/me", headers=session_headers)
    assert me.json()["demo_mode"] is True
    r = await client.patch(
        "/api/v1/sessions/me", json={"demo_mode": False}, headers={**session_headers, **ik()}
    )
    assert r.status_code == 200 and r.json()["demo_mode"] is False


async def test_unknown_token_401(client):
    r = await client.get("/api/v1/sessions/me", headers={"X-Session-Token": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "SESSION_INVALID"


async def test_idempotent_replay_and_conflict(client, session_headers):
    key = {"Idempotency-Key": "k-" + uuid.uuid4().hex}
    a = await client.patch(
        "/api/v1/sessions/me", json={"preferences": {"x": 1}}, headers={**session_headers, **key}
    )
    b = await client.patch(
        "/api/v1/sessions/me", json={"preferences": {"x": 1}}, headers={**session_headers, **key}
    )
    assert a.status_code == b.status_code == 200
    assert b.headers.get("Idempotent-Replayed") == "true" and a.json() == b.json()
    c = await client.patch(
        "/api/v1/sessions/me", json={"preferences": {"x": 2}}, headers={**session_headers, **key}
    )
    assert c.status_code == 422 and c.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


async def test_location_search_api(client, seeded):
    r = await client.get("/api/v1/locations/search", params={"q": "De", "kinds": "city"})
    names = [i["name"] for i in r.json()["items"]]
    assert names[:3] == ["Delhi", "Dehradun", "Deoghar"]
    r = await client.get("/api/v1/locations/search", params={"q": "Banglore"})
    assert r.json()["items"][0]["id"] == "city:bengaluru"
    r = await client.get("/api/v1/locations/search", params={"q": "Aurangabad", "kinds": "city"})
    assert {i["state"] for i in r.json()["items"] if i["name"] == "Aurangabad"} == {"Maharashtra", "Bihar"}


async def test_location_validation(client):
    r = await client.get("/api/v1/locations/search", params={"q": "x" * 65})
    assert r.status_code == 400
    r = await client.get("/api/v1/locations/city:atlantis")
    assert r.status_code == 404


async def test_location_detail_members(client, seeded):
    r = await client.get("/api/v1/locations/city:dehradun")
    ids = {m["id"] for m in r.json()["members"]}
    assert {"stn:DDN", "apt:DED"} <= ids


async def test_rls_enabled_on_all_tables(db):
    rows = (
        await db.execute(
            text(
                "SELECT relname, relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname = current_schema() AND c.relkind='r' AND relname <> 'alembic_version'"
            )
        )
    ).all()
    assert len(rows) == 31  # 30 from 0001 + heritage_sites (0002)
    assert all(r[1] for r in rows), [r[0] for r in rows if not r[1]]


@pytest.mark.parametrize("path", ["/api/v1/sessions/me"])
async def test_requires_session(client, path):
    assert (await client.get(path)).status_code == 401
