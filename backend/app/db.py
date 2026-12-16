"""Async engine (Supabase session pooler, D-001), session factory, get_db, session_scope() for tasks."""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Any, TypeVar

from sqlalchemy import Engine, event, exc
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.errors import NotReady

_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


T = TypeVar("T")


def run_async[T](coro: Coroutine[Any, Any, T]) -> T:
    """asyncio.run for scripts and Alembic. psycopg's async mode cannot use Windows' default
    ProactorEventLoop, so on Windows a SelectorEventLoop is used (D-020)."""
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    return asyncio.run(coro)


def to_async_url(url: str) -> str:
    for prefix in ("postgresql://", "postgres://", "postgresql+psycopg2://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


# A pooled connection idle longer than this is pinged before reuse (D-025). Connections used more recently skip the
# ping: on the laptop → Supabase link every round trip costs ~80 ms, and an unconditional pre-ping was one of the
# three round trips of a simple read.
IDLE_PING_AFTER_S = 30.0


def install_idle_ping(sync_engine: Engine, idle_s: float = IDLE_PING_AFTER_S) -> None:
    """Pessimistic disconnect handling, only for idle connections (SQLAlchemy "custom pessimistic ping" pattern).
    A failed ping raises DisconnectionError, so the pool discards that connection and checks out a fresh one."""
    pool = sync_engine.pool
    dialect = sync_engine.dialect

    @event.listens_for(pool, "checkin")
    def _mark(dbapi_connection, record) -> None:  # noqa: ANN001
        record.info["md_checkin"] = time.monotonic()

    @event.listens_for(pool, "checkout")
    def _ping_if_idle(dbapi_connection, record, proxy) -> None:  # noqa: ANN001
        last = record.info.get("md_checkin")
        if last is None or time.monotonic() - last < idle_s:
            return  # brand-new or recently used connection
        try:
            dialect.do_ping(dbapi_connection)
        except Exception as e:  # noqa: BLE001
            raise exc.DisconnectionError() from e


class QueryTimer:
    """Database time and query count for one request (D-026). Read by the request middleware."""

    __slots__ = ("count", "seconds")

    def __init__(self) -> None:
        self.seconds = 0.0
        self.count = 0


_query_timer: ContextVar[QueryTimer | None] = ContextVar("query_timer", default=None)


def start_query_timer() -> QueryTimer:
    """Starts counting queries for the current request; tasks it spawns share the same timer."""
    timer = QueryTimer()
    _query_timer.set(timer)
    return timer


def install_query_timer(sync_engine: Engine) -> None:
    """Adds each statement's execution time to the current request's QueryTimer, if one is running. SQLAlchemy's
    async greenlets carry contextvars, so this works for the async engine too."""

    @event.listens_for(sync_engine, "before_cursor_execute")
    def _start(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        conn.info.setdefault("query_t0", []).append(time.perf_counter())

    @event.listens_for(sync_engine, "after_cursor_execute")
    def _stop(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        starts = conn.info.get("query_t0")
        if not starts:
            return
        took = time.perf_counter() - starts.pop()
        timer = _query_timer.get()
        if timer is not None:
            timer.seconds += took
            timer.count += 1


def make_engine(url: str, **kw) -> AsyncEngine:
    engine = create_async_engine(
        to_async_url(url),
        pool_size=kw.pop("pool_size", 5),
        max_overflow=kw.pop("max_overflow", 2),
        pool_pre_ping=False,  # replaced by install_idle_ping (D-025)
        pool_recycle=300,
        connect_args={"prepare_threshold": None, **kw.pop("connect_args", {})},
        **kw,
    )
    install_idle_ping(engine.sync_engine)
    install_query_timer(engine.sync_engine)
    return engine


def init_engine(url: str | None = None, **kw) -> AsyncEngine | None:
    global _engine, _factory
    url = url or get_settings().database_url
    if not url:
        return None
    _engine = make_engine(url, **kw)
    _factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def set_engine(engine: AsyncEngine) -> None:
    global _engine, _factory
    _engine = engine
    _factory = async_sessionmaker(engine, expire_on_commit=False)


def get_engine() -> AsyncEngine | None:
    return _engine


async def dispose_engine() -> None:
    global _engine, _factory
    if _engine is not None:
        await _engine.dispose()
    _engine, _factory = None, None


def session_factory() -> async_sessionmaker[AsyncSession]:
    if _factory is None:
        raise NotReady("Database is not configured.")
    return _factory


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory()() as session:
        yield session


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Short unit-of-work session for background tasks; commits on success."""
    async with session_factory()() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise
