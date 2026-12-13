"""sim_ledger access (§6.4, §11.3): the simulators' "supplier side", separate from bookings.

Only the simulated adapters use this module; it never imports booking code or touches `bookings`.
Each write is committed in its own transaction, before any injected timeout is raised (§11.3), so
reconciliation runs against a genuinely separate record. Operations are lowercase ('book', 'cancel').
A book row counts while it is CONFIRMED and no CANCELLED row exists for the same supplier_ref.
Seats per booking come from payload["passengers"]; the departure from payload["service_id"].
"""

from __future__ import annotations

from typing import Any, Protocol


class LedgerReader(Protocol):
    async def booked_seats(self, provider_id: str, service_ids: list[str]) -> dict[str, int]: ...


class Ledger(LedgerReader, Protocol):
    async def get(self, idempotency_key: str) -> dict[str, Any] | None: ...
    async def write(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Insert once per idempotency_key; returns the stored row (the original one on a repeat)."""
        ...

    async def by_supplier_ref(
        self, provider_id: str, supplier_ref: str, operation: str
    ) -> dict[str, Any] | None: ...


def count_booked(rows: list[dict[str, Any]], provider_id: str, service_ids: set[str]) -> dict[str, int]:
    cancelled = {
        r["supplier_ref"]
        for r in rows
        if r["provider_id"] == provider_id and r["operation"] == "cancel" and r["status"] == "CANCELLED"
    }
    out: dict[str, int] = {}
    for r in rows:
        sid = (r.get("payload") or {}).get("service_id")
        if (
            r["provider_id"] == provider_id
            and r["operation"] == "book"
            and r["status"] == "CONFIRMED"
            and sid in service_ids
            and r["supplier_ref"] not in cancelled
        ):
            out[sid] = out.get(sid, 0) + int((r.get("payload") or {}).get("passengers", 1))
    return out


class MemoryLedger:
    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.rows = rows or []

    async def booked_seats(self, provider_id, service_ids):
        return count_booked(self.rows, provider_id, set(service_ids))

    async def get(self, idempotency_key):
        return next((dict(r) for r in self.rows if r.get("idempotency_key") == idempotency_key), None)

    async def write(self, entry):
        existing = await self.get(entry["idempotency_key"])
        if existing:
            return existing
        self.rows.append(dict(entry))
        return dict(entry)

    async def by_supplier_ref(self, provider_id, supplier_ref, operation):
        return next(
            (
                dict(r)
                for r in self.rows
                if r["provider_id"] == provider_id
                and r.get("supplier_ref") == supplier_ref
                and r["operation"] == operation
            ),
            None,
        )


class DbLedger:
    SQL = """
        SELECT b.payload->>'service_id' AS sid,
               COALESCE(SUM(COALESCE((b.payload->>'passengers')::int, 1)), 0) AS seats
        FROM sim_ledger b
        WHERE b.provider_id = :p AND b.operation = 'book' AND b.status = 'CONFIRMED'
          AND b.payload->>'service_id' = ANY(:sids)
          AND NOT EXISTS (SELECT 1 FROM sim_ledger c WHERE c.provider_id = b.provider_id
                          AND c.operation = 'cancel' AND c.status = 'CANCELLED'
                          AND c.supplier_ref = b.supplier_ref)
        GROUP BY 1
    """

    async def booked_seats(self, provider_id, service_ids):
        if not service_ids:
            return {}
        from sqlalchemy import text

        from app.db import session_scope

        async with session_scope() as db:
            rows = await db.execute(text(self.SQL), {"p": provider_id, "sids": list(service_ids)})
            return {r.sid: int(r.seats) for r in rows}

    async def get(self, idempotency_key):
        from app.db import session_scope
        from app.db_models import SimLedger

        async with session_scope() as db:
            row = await db.get(SimLedger, idempotency_key)
            return _row(row) if row else None

    async def write(self, entry):
        from sqlalchemy.dialects.postgresql import insert

        from app.db import session_scope
        from app.db_models import SimLedger

        async with session_scope() as db:  # own transaction, committed before returning
            await db.execute(
                insert(SimLedger).values(**entry).on_conflict_do_nothing(index_elements=["idempotency_key"])
            )
        return await self.get(entry["idempotency_key"])

    async def by_supplier_ref(self, provider_id, supplier_ref, operation):
        from sqlalchemy import select

        from app.db import session_scope
        from app.db_models import SimLedger

        async with session_scope() as db:
            row = (
                await db.execute(
                    select(SimLedger).where(
                        SimLedger.provider_id == provider_id,
                        SimLedger.supplier_ref == supplier_ref,
                        SimLedger.operation == operation,
                    )
                )
            ).scalar_one_or_none()
            return _row(row) if row else None


def _row(r) -> dict[str, Any]:
    return {
        "idempotency_key": r.idempotency_key,
        "provider_id": r.provider_id,
        "operation": r.operation,
        "client_reference": r.client_reference,
        "status": r.status,
        "supplier_ref": r.supplier_ref,
        "payload": r.payload or {},
    }
