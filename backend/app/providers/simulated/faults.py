"""FaultInjector (§11.4): demo faults armed on a journey leg/operation, consumed by the simulated adapters.

target = {"leg_seq": int, "operation": "book" | "cancel" | "quote" | "disrupt"}. Faults with a due_at are
scheduled (fired by process_due, not by an adapter call). Taking a fault decrements remaining_uses in its own
transaction, so a consumed fault never fires twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

FAULT_TYPES = (
    "REJECT",
    "TIMEOUT_THEN_CONFIRM",
    "TIMEOUT_THEN_FAIL",
    "DUPLICATE_CONFIRM",
    "CANCEL_FAIL",
    "PRICE_CHANGED",
    "DISRUPT_AFTER_CONFIRM",
)
OPERATIONS = ("book", "cancel", "quote", "disrupt")


@dataclass
class Fault:
    fault_type: str
    params: dict[str, Any] = field(default_factory=dict)


class FaultStore(Protocol):
    async def take(self, journey_id: str, leg_seq: int, operation: str) -> Fault | None: ...


class NoFaults:
    async def take(self, journey_id, leg_seq, operation):
        return None


@dataclass
class MemoryFaults:
    """[{journey_id, leg_seq, operation, fault_type, params, remaining_uses, due_at}]"""

    armed: list[dict[str, Any]] = field(default_factory=list)

    def arm(
        self, journey_id, leg_seq, operation, fault_type, params=None, uses=1, due_at: datetime | None = None
    ):
        self.armed.append(
            {
                "journey_id": str(journey_id),
                "leg_seq": leg_seq,
                "operation": operation,
                "fault_type": fault_type,
                "params": params or {},
                "remaining_uses": uses,
                "due_at": due_at,
            }
        )

    async def take(self, journey_id, leg_seq, operation):
        for f in self.armed:
            if (
                f["journey_id"] == str(journey_id)
                and f["leg_seq"] == leg_seq
                and f["operation"] == operation
                and f["remaining_uses"] > 0
                and f["due_at"] is None
            ):
                f["remaining_uses"] -= 1
                return Fault(f["fault_type"], dict(f["params"]))
        return None


class DbFaults:
    SQL = """
        UPDATE demo_faults SET remaining_uses = remaining_uses - 1, fired_at = now()
        WHERE id = (
            SELECT id FROM demo_faults
            WHERE journey_id = :j AND (target->>'leg_seq')::int = :s AND target->>'operation' = :op
              AND remaining_uses > 0 AND due_at IS NULL
            ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
        RETURNING fault_type, params
    """

    async def take(self, journey_id, leg_seq, operation):
        from sqlalchemy import text

        from app.db import session_scope

        async with session_scope() as db:
            row = (
                await db.execute(text(self.SQL), {"j": str(journey_id), "s": leg_seq, "op": operation})
            ).first()
            return Fault(row.fault_type, row.params or {}) if row else None
