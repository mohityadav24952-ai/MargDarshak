"""Async engine (Supabase session pooler, D-001), session factory, get_db, session_scope() for tasks."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from typing import Any, TypeVar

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


def make_engine(url: str, **kw) -> AsyncEngine:
    return create_async_engine(
        to_async_url(url),
        pool_size=kw.pop("pool_size", 5),
        max_overflow=kw.pop("max_overflow", 2),
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={"prepare_threshold": None, **kw.pop("connect_args", {})},
        **kw,
    )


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
