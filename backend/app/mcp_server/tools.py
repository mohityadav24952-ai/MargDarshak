"""MCP tool implementations (§3.7): read-only, or creating search sessions only, for one demo session per
process. Same Pydantic validation and services as the web API; no booking, cancel or payment tool exists."""

from __future__ import annotations

import asyncio
import uuid
from datetime import date
from typing import Any

from app import clock
from app.db import session_scope
from app.db_models import AppSession
from app.domain.models import Passengers, TripRequirements
from app.errors import AppError, NotFound
from app.security.rate_limit import check_bucket

_session_id: uuid.UUID | None = None
MCP_CALLS_PER_MINUTE = 20


async def demo_session(db) -> AppSession:
    """A dedicated Demo Mode session for this MCP process (no token is ever issued for it)."""
    global _session_id
    if _session_id is not None:
        s = await db.get(AppSession, _session_id)
        if s is not None:
            return s
    from app.repositories import ops as ops_repo

    s = await ops_repo.create_session(db, token_hash=None, user_id=None, demo_mode=True, ip_hash=None)
    await db.commit()
    _session_id = s.id
    return s


def _limit() -> None:
    check_bucket("mcp", "local", MCP_CALLS_PER_MINUTE)


def _err(e: AppError) -> dict[str, Any]:
    return {"error": {"code": e.code, "message": e.message}}


def safe(fn):
    """Every tool returns {"error": {code, message}} instead of raising: rate limit, validation, not found and
    unexpected failures (no internal detail leaks to the client)."""
    import functools

    import structlog

    log = structlog.get_logger()

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except AppError as e:
            return _err(e)
        except ValueError as e:
            return {"error": {"code": "VALIDATION_ERROR", "message": str(e)[:300]}}
        except Exception:  # noqa: BLE001
            log.exception("mcp_tool_failed", tool=fn.__name__)
            return {"error": {"code": "INTERNAL", "message": "The tool failed; try again later."}}

    return wrapper


@safe
async def search_locations(query: str, limit: int = 8) -> dict[str, Any]:
    _limit()
    from app.services import location_service

    if not query.strip():
        raise ValueError("query must not be empty")
    async with session_scope() as db:
        out = await location_service.search(db, query[:80], None, max(1, min(limit, 20)))
    return {"results": [x.model_dump(mode="json") for x in out]}


@safe
async def plan_journey(
    origin_id: str,
    destination_id: str,
    depart_date: str,
    adults: int = 1,
    children: int = 0,
    wait_seconds: int = 30,
) -> dict[str, Any]:
    """Create a demo search session, run the search and return ranked options (provenance included)."""
    _limit()
    from app.services import search_service

    try:
        req = TripRequirements(
            origin_id=origin_id,
            destination_id=destination_id,
            depart_date=date.fromisoformat(depart_date),
            passengers=Passengers(adults=adults, children=children),
        )
        async with session_scope() as db:
            sess = await demo_session(db)
            ss = await search_service.create_search_session(db, sess)
            state = await search_service.put_requirements(db, ss, req)
            await db.commit()
            if state.status != "ready":
                return {
                    "status": "needs_input",
                    "missing_fields": state.missing_fields,
                    "conflicts": state.conflicts,
                }
            started = await search_service.start_search(db, ss)
        deadline = clock.now().timestamp() + max(5, min(wait_seconds, 60))
        while True:
            async with session_scope() as db:
                run = await search_service.get_run(db, sess, started.run_id)
            if run.status != "running" or clock.now().timestamp() > deadline:
                break
            await asyncio.sleep(1)
        return {"search_session_id": str(ss.id), "run": run.model_dump(mode="json")}
    except AppError as e:
        return _err(e)
    except ValueError as e:
        return {"error": {"code": "VALIDATION_ERROR", "message": str(e)}}


@safe
async def get_journey_option(option_id: str) -> dict[str, Any]:
    _limit()
    from app.services import search_service

    oid = uuid.UUID(option_id)
    try:
        async with session_scope() as db:
            sess = await demo_session(db)
            row, _run, ss = await search_service.get_option(db, sess, oid)
            return search_service.option_out(row, ss.is_demo).model_dump(mode="json")
    except (AppError, ValueError) as e:
        return (
            _err(e) if isinstance(e, AppError) else {"error": {"code": "VALIDATION_ERROR", "message": str(e)}}
        )


@safe
async def get_journey_status(journey_id: str) -> dict[str, Any]:
    _limit()
    from app.repositories import journeys as jrepo
    from app.services import journey_service

    jid = uuid.UUID(journey_id)
    try:
        async with session_scope() as db:
            sess = await demo_session(db)
            j = await jrepo.get_owned(db, jid, sess.id)
            if j is None:
                raise NotFound("Journey not found.")
            return _jsonable(await journey_service.read_model(db, j))
    except (AppError, ValueError) as e:
        return (
            _err(e) if isinstance(e, AppError) else {"error": {"code": "VALIDATION_ERROR", "message": str(e)}}
        )


@safe
async def ask_policy(question: str) -> dict[str, Any]:
    _limit()
    from app.agents.llm.router import get_router
    from app.services import planner_service

    if not question.strip():
        raise ValueError("question must not be empty")
    async with session_scope() as db:
        return await planner_service.policy_answer(db, get_router(), question[:500])


@safe
async def list_demo_scenarios() -> dict[str, Any]:
    _limit()
    from app.services import demo_service

    async with session_scope() as db:
        return {"scenarios": await demo_service.list_scenarios(db)}


def _jsonable(x):
    from fastapi.encoders import jsonable_encoder

    return jsonable_encoder(x)
