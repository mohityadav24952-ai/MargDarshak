"""idempotent() support over api_idempotency (§6.4).

Usage in a route:  return await run_idempotent(request, db, session, lambda: handler(...), status_code=202)
Same key + same body → stored response replayed; same key + different body → 422 IDEMPOTENCY_CONFLICT.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import AppSession
from app.errors import AppError, Conflict, IdempotencyConflict, ValidationFailed
from app.repositories import ops as ops_repo

# An unfinished reservation older than this belongs to a request that died with its process (restart, deploy,
# sleep): it is released so the same key can run again instead of answering "still in progress" for ever.
# Handlers only persist and hand work to the runner, so a live one finishes well inside this window.
STALE_RESERVATION = timedelta(seconds=60)


def request_hash(method: str, path: str, body: bytes) -> str:
    try:
        canon = json.dumps(json.loads(body or b"null"), sort_keys=True, separators=(",", ":"))
    except ValueError:
        canon = body.decode("utf-8", "replace")
    return hashlib.sha256(f"{method} {path}\n{canon}".encode()).hexdigest()


def idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "").strip()
    if not key or len(key) > 128:
        raise ValidationFailed(
            "Idempotency-Key header is required (1–128 chars).", details={"header": "Idempotency-Key"}
        )
    return key


async def run_idempotent(
    request: Request,
    db: AsyncSession,
    session: AppSession,
    handler: Callable[[], Awaitable[Any]],
    status_code: int = 200,
) -> JSONResponse:
    key = idempotency_key(request)
    # Read before the handler runs: a rollback expires `session`, and reloading an expired attribute is
    # not possible here (async), which turned every business error into a 500 (D-022).
    session_id = session.id
    body = await request.body()
    rhash = request_hash(request.method, request.url.path, body)
    endpoint = f"{request.method} {request.url.path}"
    existing = await ops_repo.get_idempotency(db, session_id, key)
    if existing is not None:
        if existing.request_hash != rhash:
            raise IdempotencyConflict()
        if existing.status_code is not None:
            return JSONResponse(
                existing.response_body,
                status_code=existing.status_code,
                headers={"Idempotent-Replayed": "true"},
            )
        released = await ops_repo.release_stale_idempotency(
            db, session_id, key, clock.now() - STALE_RESERVATION
        )
        await db.commit()
        if not released:
            raise Conflict("The original request with this Idempotency-Key is still in progress.")
    inserted = await ops_repo.reserve_idempotency(db, session_id, key, endpoint, rhash)
    await db.commit()
    if not inserted:  # lost a race with a concurrent identical request
        raise Conflict("The original request with this Idempotency-Key is still in progress.")
    try:
        result = await handler()
    except AppError as exc:
        await db.rollback()
        payload = {
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
                "request_id": getattr(request.state, "request_id", None),
            }
        }
        await ops_repo.complete_idempotency(db, session_id, key, exc.http_status, payload)
        await db.commit()
        raise
    except Exception:
        await db.rollback()
        await ops_repo.delete_idempotency(db, session_id, key)
        await db.commit()
        raise
    payload = jsonable_encoder(result)
    await ops_repo.complete_idempotency(db, session_id, key, status_code, payload)
    await db.commit()
    return JSONResponse(payload, status_code=status_code)
