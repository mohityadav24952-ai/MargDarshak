"""sim_ledger access (§6.4, §11.3): the simulators' "supplier side", separate from bookings.

P2 holds the read side used for seat counts; the write side (own transaction) arrives with supplier.py.
A BOOK row counts while it is CONFIRMED and no CANCELLED row exists for the same supplier_ref.
Seats per booking come from payload["passengers"]; the departure from payload["service_id"].
"""

from __future__ import annotations

from typing import Any, Protocol


class LedgerReader(Protocol):
    async def booked_seats(self, provider_id: str, service_ids: list[str]) -> dict[str, int]: ...


def count_booked(rows: list[dict[str, Any]], provider_id: str, service_ids: set[str]) -> dict[str, int]:
    cancelled = {
        r["supplier_ref"]
        for r in rows
        if r["provider_id"] == provider_id and r["operation"] == "CANCEL" and r["status"] == "CANCELLED"
    }
    out: dict[str, int] = {}
    for r in rows:
        sid = (r.get("payload") or {}).get("service_id")
        if (
            r["provider_id"] == provider_id
            and r["operation"] == "BOOK"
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


class DbLedger:
    SQL = """
        SELECT b.payload->>'service_id' AS sid,
               COALESCE(SUM(COALESCE((b.payload->>'passengers')::int, 1)), 0) AS seats
        FROM sim_ledger b
        WHERE b.provider_id = :p AND b.operation = 'BOOK' AND b.status = 'CONFIRMED'
          AND b.payload->>'service_id' = ANY(:sids)
          AND NOT EXISTS (SELECT 1 FROM sim_ledger c WHERE c.provider_id = b.provider_id
                          AND c.operation = 'CANCEL' AND c.status = 'CANCELLED'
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
