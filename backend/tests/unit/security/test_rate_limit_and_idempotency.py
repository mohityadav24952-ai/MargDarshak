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
