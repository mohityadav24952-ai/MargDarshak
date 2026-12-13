"""Async Alembic env. include_object ignores LangGraph checkpoint tables (§7.5)."""

import asyncio
import os

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import to_async_url
from app.db_models import Base

config = context.config
target_metadata = Base.metadata
LANGGRAPH_TABLES = {"checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}


def include_object(obj, name, type_, reflected, compare_to):
    return not (type_ == "table" and name in LANGGRAPH_TABLES)


def _url() -> str:
    from app.config import get_settings

    s = get_settings()
    url = os.environ.get("ALEMBIC_DATABASE_URL") or s.database_url_direct or s.database_url
    if not url:
        raise SystemExit("Set DATABASE_URL_DIRECT (Supabase session pooler URL) to run migrations.")
    return to_async_url(url)


def run_offline() -> None:
    context.configure(
        url=_url(), target_metadata=target_metadata, include_object=include_object, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = create_async_engine(_url(), connect_args={"prepare_threshold": None})
    async with engine.connect() as conn:
        await conn.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    asyncio.run(run_online())
