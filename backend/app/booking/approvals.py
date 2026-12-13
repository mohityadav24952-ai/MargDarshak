"""Approvals (§6.6): exact action set + payload_hash = sha256(canonical JSON); 30-minute expiry evaluated
lazily from expires_at (no timer). The decision must echo the hash; executors recompute it before acting."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Any

from app.db_models import Approval

TTL = timedelta(minutes=30)
PRICE_INCREASE_THRESHOLD = 0.05
KINDS = ("CANCEL_CONFIRMED", "PRICE_INCREASE", "RECOVERY_PLAN")


def canonical(summary: dict[str, Any]) -> str:
    return json.dumps(summary, sort_keys=True, separators=(",", ":"), default=str)


def payload_hash(summary: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(summary).encode()).hexdigest()


def new_approval(
    journey_id: uuid.UUID, kind: str, summary: dict[str, Any], now: datetime, saga_id=None
) -> Approval:
    assert kind in KINDS
    return Approval(
        id=uuid.uuid4(),
        journey_id=journey_id,
        saga_id=saga_id,
        kind=kind,
        summary=summary,
        payload_hash=payload_hash(summary),
        status="PENDING",
        expires_at=now + TTL,
        created_at=now,
    )


def is_expired(a: Approval, now: datetime) -> bool:
    return a.status == "PENDING" and now >= a.expires_at


def valid_for_execution(a: Approval | None, now: datetime) -> bool:
    """Re-read right before each guarded step: APPROVED and the stored summary still hashes to payload_hash."""
    return a is not None and a.status == "APPROVED" and payload_hash(a.summary) == a.payload_hash


def price_increase(old_minor: int | None, new_minor: int | None) -> float | None:
    if not old_minor or new_minor is None:
        return None
    pct = (new_minor - old_minor) / old_minor
    return pct if pct > PRICE_INCREASE_THRESHOLD else None
