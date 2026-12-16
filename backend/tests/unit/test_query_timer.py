"""D-026: per-request database time and query count, reported in Server-Timing and the request log."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.db import _query_timer, install_query_timer, start_query_timer


def test_counts_queries_and_time_for_the_current_request():
    eng = create_engine("sqlite://")
    install_query_timer(eng)
    timer = start_query_timer()
    with eng.connect() as c:
        c.execute(text("SELECT 1"))
        c.execute(text("SELECT 2"))
    assert timer.count == 2
    assert timer.seconds >= 0


def test_no_timer_means_nothing_is_recorded():
    eng = create_engine("sqlite://")
    install_query_timer(eng)

    async def outside_a_request() -> None:
        _query_timer.set(None)
        with eng.connect() as c:
            c.execute(text("SELECT 1"))  # must not fail without a timer

    asyncio.run(outside_a_request())


def test_every_response_carries_server_timing():
    from app.main import create_app

    # No `with`: the lifespan (which would connect to the database) does not run.
    r = TestClient(create_app()).get("/api/v1/healthz")
    st = r.headers["server-timing"]
    assert st.startswith("app;dur=")
    assert "db;dur=" in st and 'queries"' in st
