"""Simulated booking execution (§5.2, §11.3, §11.4). Demo Mode only; writes only sim_ledger.

SimCore implements book / get_status / cancel / requote once; sim_supplier (real flight/train offers in demo
journeys), sim_bus and sim_rooms use it with their own provider id. Every outcome is recorded in the ledger
(own transaction) before an injected timeout is raised, so reconciliation through get_status() sees a record
that MargDarshak never wrote. Fees and refunds are simulated and labelled as such in fare_rules.
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from app import clock
from app.domain.enums import Mode, Provenance
from app.domain.money import PriceRange
from app.providers.base import (
    BookRequest,
    BookResult,
    CancelRequest,
    CancelResult,
    Capability,
    DemoIsolationError,
    ProviderAdapter,
    ProviderTimeout,
    Quote,
)
from app.providers.simulated.faults import FaultStore, NoFaults
from app.providers.simulated.ledger import Ledger

# Used when the offer carries no cancellation rules (e.g. a real cached flight booked in the demo).
DEFAULT_SIM_RULES = [
    {"hours_before_departure": 72, "fee_pct": 0.10, "flat_fee_minor": 0},
    {"hours_before_departure": 24, "fee_pct": 0.25, "flat_fee_minor": 0},
    {"hours_before_departure": 3, "fee_pct": 0.50, "flat_fee_minor": 0},
    {"hours_before_departure": 0, "fee_pct": 1.0, "flat_fee_minor": 0},
]
QUOTE_TTL = timedelta(minutes=30)

CapacityFn = Callable[[BookRequest], Awaitable[int | None]]  # free seats/rooms, None = unlimited


def supplier_ref_for(provider_id: str, key: str) -> str:
    prefix = {"sim_bus": "SIMBUS", "sim_rooms": "SIMROOM"}.get(provider_id, "SIM")
    return f"{prefix}-{hashlib.sha256(key.encode()).hexdigest()[:6].upper()}"


def offer_price_minor(offer: dict[str, Any]) -> int | None:
    p = offer.get("price") or {}
    return p.get("min_minor")


def offer_rules(offer: dict[str, Any]) -> list[dict[str, Any]]:
    attrs = offer.get("attributes") or {}
    rules = (attrs.get("cancellation_rules") or {}).get("value") if isinstance(attrs, dict) else None
    return rules or DEFAULT_SIM_RULES


def fee_for(rules: list[dict[str, Any]], amount_minor: int, depart_at: datetime | None, now: datetime) -> int:
    """Rules are ordered by hours_before_departure descending; the first one the cancel time satisfies applies."""
    if depart_at is None:  # no departure time known: the most lenient (earliest) rule applies
        r = max(rules, key=lambda r: r["hours_before_departure"])
        return min(amount_minor, int(round(amount_minor * r["fee_pct"])) + int(r.get("flat_fee_minor", 0)))
    hours = (depart_at - now).total_seconds() / 3600
    for r in sorted(rules, key=lambda r: -r["hours_before_departure"]):
        if hours >= r["hours_before_departure"]:
            return min(
                amount_minor, int(round(amount_minor * r["fee_pct"])) + int(r.get("flat_fee_minor", 0))
            )
    return amount_minor


class SimCore:
    def __init__(
        self,
        provider_id: str,
        ledger: Ledger,
        faults: FaultStore | None = None,
        capacity: CapacityFn | None = None,
    ):
        self.provider_id, self.ledger, self.faults, self.capacity = (
            provider_id,
            ledger,
            faults or NoFaults(),
            capacity,
        )

    @staticmethod
    def guard(is_demo: bool) -> None:
        if not is_demo:
            raise DemoIsolationError("simulated adapter called outside Demo Mode")

    def _result(self, row: dict[str, Any], duplicate: bool = False) -> BookResult:
        p = row.get("payload") or {}
        if row["status"] == "CONFIRMED":
            return BookResult(
                status="CONFIRMED",
                supplier_ref=row["supplier_ref"],
                amount_minor=p.get("amount_minor"),
                fare_rules=p.get("fare_rules") or {},
                duplicate=duplicate,
            )
        return BookResult(status="REJECTED", reason=p.get("reason") or "REJECTED")

    async def book(self, req: BookRequest) -> BookResult:
        self.guard(req.is_demo)
        existing = await self.ledger.get(req.idempotency_key)
        if existing and existing["operation"] == "book":
            return self._result(existing)  # idempotent replay of the same step key
        fault = await self.faults.take(req.journey_id, req.leg_seq, "book")
        ft = fault.fault_type if fault else None
        base = {
            "idempotency_key": req.idempotency_key,
            "provider_id": self.provider_id,
            "operation": "book",
            "client_reference": req.client_reference,
        }
        if ft == "TIMEOUT_THEN_FAIL":
            raise ProviderTimeout("simulated timeout (nothing recorded)")
        if ft == "REJECT":
            await self.ledger.write(
                base | {"status": "REJECTED", "supplier_ref": None, "payload": {"reason": "SOLD_OUT"}}
            )
            return BookResult(status="REJECTED", reason="SOLD_OUT")
        if self.capacity is not None:
            free = await self.capacity(req)
            if free is not None and free < req.passengers:
                await self.ledger.write(
                    base | {"status": "REJECTED", "supplier_ref": None, "payload": {"reason": "SOLD_OUT"}}
                )
                return BookResult(status="REJECTED", reason="SOLD_OUT")
        unit = offer_price_minor(req.offer)
        amount = unit * req.passengers if unit is not None else None
        rules = offer_rules(req.offer)
        fare_rules = {"source": "simulated", "provenance": str(Provenance.SIMULATED), "cancellation": rules}
        row = await self.ledger.write(
            base
            | {
                "status": "CONFIRMED",
                "supplier_ref": supplier_ref_for(self.provider_id, req.idempotency_key),
                "payload": {
                    "service_id": req.offer.get("service_id"),
                    "passengers": req.passengers,
                    "amount_minor": amount,
                    "depart_at": req.offer.get("depart_at"),
                    "fare_rules": fare_rules,
                },
            }
        )
        if ft == "TIMEOUT_THEN_CONFIRM":
            raise ProviderTimeout("simulated timeout after the supplier recorded a confirmation")
        return self._result(row, duplicate=ft == "DUPLICATE_CONFIRM")

    async def get_status(self, idempotency_key: str, supplier_ref: str | None = None) -> BookResult:
        row = await self.ledger.get(idempotency_key)
        if row is None and supplier_ref:
            row = await self.ledger.by_supplier_ref(self.provider_id, supplier_ref, "book")
        if row is None or row["operation"] != "book":
            return BookResult(status="NOT_FOUND")
        return self._result(row)

    async def cancel(self, req: CancelRequest) -> CancelResult:
        self.guard(req.is_demo)
        existing = await self.ledger.get(req.idempotency_key)
        if existing and existing["operation"] == "cancel":
            p = existing.get("payload") or {}
            return CancelResult(
                status=existing["status"], refund_minor=p.get("refund_minor"), fee_minor=p.get("fee_minor")
            )
        booked = await self.ledger.by_supplier_ref(self.provider_id, req.supplier_ref or "", "book")
        if booked is None or booked["status"] != "CONFIRMED":
            return CancelResult(status="NOT_FOUND", reason="no confirmed booking with this reference")
        fault = await self.faults.take(req.journey_id, req.leg_seq, "cancel")
        if fault and fault.fault_type == "CANCEL_FAIL":
            # Rejections are not recorded under the step key, so a retry with the same key can still succeed.
            return CancelResult(
                status="CANCEL_REJECTED", reason="operator rejected the cancellation (simulated)"
            )
        p = booked.get("payload") or {}
        amount = p.get("amount_minor") or 0
        dep = datetime.fromisoformat(p["depart_at"]) if p.get("depart_at") else None
        fee = fee_for(
            (p.get("fare_rules") or {}).get("cancellation") or DEFAULT_SIM_RULES, amount, dep, clock.now()
        )
        await self.ledger.write(
            {
                "idempotency_key": req.idempotency_key,
                "provider_id": self.provider_id,
                "operation": "cancel",
                "client_reference": req.client_reference,
                "status": "CANCELLED",
                "supplier_ref": req.supplier_ref,
                "payload": {"fee_minor": fee, "refund_minor": amount - fee},
            }
        )
        return CancelResult(status="CANCELLED", fee_minor=fee, refund_minor=amount - fee)

    async def requote(self, req: BookRequest) -> Quote:
        self.guard(req.is_demo)
        unit = offer_price_minor(req.offer)
        if unit is None:
            raise ValueError("offer has no price to quote")
        fault = await self.faults.take(req.journey_id, req.leg_seq, "quote")
        if fault and fault.fault_type == "PRICE_CHANGED":
            unit = int(round(unit * (1 + float(fault.params.get("pct", 12)) / 100)))
        return Quote(
            option_ref=req.offer.get("option_ref", ""),
            price=PriceRange.exact(unit),
            expires_at=clock.now() + QUOTE_TTL,
        )


BOOKING_CAPS = (
    Capability.QUOTE | Capability.BOOK | Capability.STATUS | Capability.CANCEL | Capability.REFUND_INFO
)


class SimulatedSupplier(ProviderAdapter):
    """Books real flight/train offers inside demo journeys; issues no ticket."""

    id = "sim_supplier"
    mode = "ANY"
    display_name = "Simulated supplier (demo)"
    capabilities = BOOKING_CAPS
    is_simulated = True
    default_provenance = Provenance.SIMULATED

    def __init__(self, ledger: Ledger, faults: FaultStore | None = None):
        self.core = SimCore(self.id, ledger, faults)

    async def book(self, req):
        return await self.core.book(req)

    async def get_status(self, idempotency_key, supplier_ref):
        return await self.core.get_status(idempotency_key, supplier_ref)

    async def cancel(self, req):
        return await self.core.cancel(req)

    async def requote(self, req):
        return await self.core.requote(req)


__all__ = ["SimCore", "SimulatedSupplier", "fee_for", "Mode"]
