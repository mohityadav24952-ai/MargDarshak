"""Kick-driven Saga runner (§6.8). Postgres is the only source of progress; this task is an accelerator.

kick() starts one loop if none is running. The loop claims due steps (FOR UPDATE SKIP LOCKED + 60 s lease)
and keeps going only while a step is due within 30 s; then it exits and issues no further queries.
recover() at startup moves RUNNING steps with expired leases to RECONCILING (never re-executes a book call),
marks running search runs as interrupted, and kicks once.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import structlog

from app import clock

log = structlog.get_logger()

KEEPALIVE = timedelta(seconds=30)
_task: asyncio.Task | None = None
_tasks: set[asyncio.Task] = set()
_kicked_again = False


def kick(registry=None) -> asyncio.Task | None:
    global _task, _kicked_again
    if _task is not None and not _task.done():
        _kicked_again = True
        return _task
    try:
        _task = asyncio.get_running_loop().create_task(run(registry))
    except RuntimeError:
        return None
    _tasks.add(_task)
    _task.add_done_callback(_tasks.discard)
    return _task


async def run(registry=None, max_steps: int = 1000, wait_for_future: bool = True) -> int:
    """Execute due steps until nothing is due within KEEPALIVE. Returns the number of steps executed.

    wait_for_future=False returns as soon as nothing is due now (tests drive time with a frozen clock, under
    which a future step never becomes due and the keep-alive wait would never end)."""
    global _kicked_again
    from app.booking import steps
    from app.db import session_scope
    from app.providers.registry import get_registry
    from app.repositories import saga as saga_repo

    registry = registry or get_registry()
    done = 0
    while done < max_steps:
        _kicked_again = False
        async with session_scope() as db:
            step = await saga_repo.claim_due(db, clock.now())
            step_id = step.id if step else None
        if step_id is not None:
            try:
                await steps.execute(step_id, registry)
            except Exception:  # noqa: BLE001 — the lease expires and recover()/next kick reconciles
                log.exception("saga_step_crashed", step_id=str(step_id))
            done += 1
            continue
        if not wait_for_future:
            break
        async with session_scope() as db:
            nxt = await saga_repo.any_due_within(db, clock.now() + KEEPALIVE)
        if nxt is None and not _kicked_again:
            break
        wait = 0.05 if nxt is None else max(0.05, (nxt - clock.now()).total_seconds())
        await asyncio.sleep(min(wait, KEEPALIVE.total_seconds()))
    return done


async def recover(registry=None) -> None:
    from sqlalchemy import update

    from app.db import session_scope
    from app.db_models import SearchRun
    from app.repositories import saga as saga_repo

    now = clock.now()
    async with session_scope() as db:
        for s in await saga_repo.expired_running(db, now):
            s.status = "RECONCILING"
            s.lease_until = None
            s.next_attempt_at = now
            s.result = {**(s.result or {}), "reconcile_attempts": 0, "recovered_after_restart": True}
        await db.execute(
            update(SearchRun)
            .where(SearchRun.status == "running", SearchRun.heartbeat_at < now - timedelta(seconds=60))
            .values(status="failed", error="interrupted", finished_at=now)
        )
    kick(registry)
