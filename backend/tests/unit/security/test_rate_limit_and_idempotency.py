from __future__ import annotations

from app.security.idempotency import request_hash
from app.security.rate_limit import TokenBucket, window_start


def test_token_bucket_limits_and_refills():
    b = TokenBucket(rate_per_minute=60, burst=2)
    assert b.take("ip", now=0.0) == 0
    assert b.take("ip", now=0.0) == 0
    wait = b.take("ip", now=0.0)
    assert 0 < wait <= 1.0
    assert b.take("ip", now=1.1) == 0
    assert b.take("other", now=0.0) == 0


def test_request_hash_is_canonical_json():
    a = request_hash("POST", "/x", b'{"a":1,"b":2}')
    b = request_hash("POST", "/x", b'{ "b": 2, "a": 1 }')
    c = request_hash("POST", "/x", b'{"a":1,"b":3}')
    assert a == b != c


def test_window_start_alignment():
    from datetime import UTC, datetime

    ws = window_start(600, datetime(2027, 1, 1, 10, 7, 30, tzinfo=UTC))
    assert ws == datetime(2027, 1, 1, 10, 0, tzinfo=UTC)


# ------------------------------------------------------------------ stale reservations (D-030)


class _Row:
    def __init__(self, rhash, status_code=None):
        self.request_hash, self.status_code, self.response_body = rhash, status_code, None


class _Db:
    async def commit(self):
        pass

    async def rollback(self):
        pass


def _request(body: bytes = b"{}"):
    from starlette.requests import Request

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/journeys/j/book-all",
        "headers": [(b"idempotency-key", b"k1")],
        "query_string": b"",
    }
    return Request(scope, receive)


async def test_unfinished_reservation_is_released_only_when_stale(monkeypatch):
    import types

    import pytest

    from app.errors import Conflict
    from app.repositories import ops as ops_repo
    from app.security import idempotency as idem

    rhash = request_hash("POST", "/api/v1/journeys/j/book-all", b"{}")
    state = {"stale": False, "ran": 0}

    async def get(db, sid, key):
        return _Row(rhash)

    async def release(db, sid, key, older_than):
        return state["stale"]

    async def reserve(db, sid, key, endpoint, h):
        return True

    async def complete(db, sid, key, code, body):
        pass

    monkeypatch.setattr(ops_repo, "get_idempotency", get)
    monkeypatch.setattr(ops_repo, "release_stale_idempotency", release)
    monkeypatch.setattr(ops_repo, "reserve_idempotency", reserve)
    monkeypatch.setattr(ops_repo, "complete_idempotency", complete)
    session = types.SimpleNamespace(id="s1")

    async def handler():
        state["ran"] += 1
        return {"ok": True}

    with pytest.raises(Conflict):  # a live request still holds the key
        await idem.run_idempotent(_request(), _Db(), session, handler, 202)
    assert state["ran"] == 0
    state["stale"] = True  # its process died: the key runs again instead of "in progress" for ever
    res = await idem.run_idempotent(_request(), _Db(), session, handler, 202)
    assert res.status_code == 202 and state["ran"] == 1
