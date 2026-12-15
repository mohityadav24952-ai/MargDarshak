"""D-025: pooled connections are pinged only after sitting idle; a failed ping swaps in a fresh connection."""

from __future__ import annotations

import time

from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool

from app.db import install_idle_ping


def _engine(idle_s: float):
    eng = create_engine("sqlite://", poolclass=QueuePool, pool_size=1, max_overflow=0)
    pings: list[int] = []
    real = eng.dialect.do_ping

    def counting_ping(dbapi_connection):  # noqa: ANN001
        pings.append(1)
        return real(dbapi_connection)

    eng.dialect.do_ping = counting_ping  # type: ignore[method-assign]
    install_idle_ping(eng, idle_s=idle_s)
    return eng, pings


def test_recently_used_connection_is_not_pinged():
    eng, pings = _engine(idle_s=60)
    for _ in range(5):
        with eng.connect() as c:
            c.execute(text("SELECT 1"))
    assert pings == []


def test_idle_connection_is_pinged_once_on_reuse():
    eng, pings = _engine(idle_s=0.05)
    with eng.connect() as c:
        c.execute(text("SELECT 1"))
    time.sleep(0.1)
    with eng.connect() as c:
        c.execute(text("SELECT 1"))
    assert len(pings) == 1


def test_failed_ping_replaces_the_connection():
    eng, _ = _engine(idle_s=0.0)
    with eng.connect() as c:
        first = c.connection.dbapi_connection
    calls = {"n": 0}

    def broken_once(dbapi_connection):  # noqa: ANN001
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("server closed the connection")
        return True

    eng.dialect.do_ping = broken_once  # type: ignore[method-assign]
    with eng.connect() as c:
        assert c.execute(text("SELECT 1")).scalar_one() == 1
        assert c.connection.dbapi_connection is not first
