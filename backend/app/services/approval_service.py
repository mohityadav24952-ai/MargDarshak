"""Approval reads/decisions (§6.6). Reads run process_due so expiry is evaluated lazily."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.booking import orchestrator
from app.db_models import Approval, AppSession, Journey
from app.errors import NotFound
from app.repositories import journeys as jrepo
from app.services import due


def out(a: Approval, j: Journey) -> dict:
    return {
        "id": a.id,
        "journey_id": a.journey_id,
        "kind": a.kind,
        "status": a.status,
        "summary": a.summary,
        "payload_hash": a.payload_hash,
        "expires_at": a.expires_at,
        "decided_at": a.decided_at,
        "saga_id": a.saga_id,
        "is_demo": j.is_demo,
    }


async def _owned(db: AsyncSession, sess: AppSession, approval_id: uuid.UUID) -> tuple[Approval, Journey]:
    found = await jrepo.approval_owned(db, approval_id, sess.id)
    if not found:
        raise NotFound("Approval not found.")
    return found


async def get(db: AsyncSession, sess: AppSession, approval_id: uuid.UUID) -> dict:
    a, j = await _owned(db, sess, approval_id)
    await due.process_due(db, j)
    await db.refresh(a)
    return out(a, j)


async def decide(
    db: AsyncSession, sess: AppSession, approval_id: uuid.UUID, decision: str, payload_hash: str
) -> dict:
    a, j = await _owned(db, sess, approval_id)
    a = await orchestrator.decide(db, j, a, decision, payload_hash)
    return out(a, j)
