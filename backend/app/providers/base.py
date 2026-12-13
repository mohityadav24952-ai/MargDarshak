"""ProviderAdapter contract, capabilities, typed errors, request/result models (§5.1)."""

from __future__ import annotations

from datetime import datetime
from enum import Flag, auto
from typing import Any, ClassVar

from pydantic import BaseModel, Field

from app.domain.enums import Mode, Provenance
from app.domain.models import LegOption, LegQuery
from app.domain.money import PriceRange


class Capability(Flag):
    NONE = 0
    SEARCH = auto()
    QUOTE = auto()
    AVAILABILITY = auto()
    BOOK = auto()
    STATUS = auto()
    CANCEL = auto()
    REFUND_INFO = auto()
    HANDOFF = auto()

    def names(self) -> list[str]:
        return [c.name for c in Capability if c.name != "NONE" and c in self]


class ProviderError(Exception):
    retryable = False


class ProviderTimeout(ProviderError):
    retryable = True


class ProviderRateLimited(ProviderError):
    retryable = True


class ProviderRejected(ProviderError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ProviderUnavailable(ProviderError):
    retryable = True


class ProviderServerError(ProviderError):
    """5xx after the request was sent: outcome unknown → reconcile (§6.5)."""

    retryable = True


class QuotaExhausted(ProviderError):
    pass


class CapabilityNotSupported(ProviderError):
    pass


class DemoIsolationError(ProviderError):
    pass


class SearchResult(BaseModel):
    real_options: list[LegOption] = []
    simulated_options: list[LegOption] = []
    provenance: Provenance = Provenance.UNAVAILABLE
    fetched_at: datetime | None = None
    note: str | None = None  # e.g. "live flight quota reached; showing cached prices"
    handoff_links: list[dict[str, str]] = []  # [{"title": ..., "url": ...}]


class Quote(BaseModel):
    option_ref: str
    price: PriceRange
    expires_at: datetime


class Availability(BaseModel):
    option_ref: str
    available: bool
    seats: int | None = None


class BookRequest(BaseModel):
    idempotency_key: str = Field(min_length=8)
    client_reference: str  # our leg id
    journey_id: str
    leg_seq: int
    offer: dict[str, Any]  # LegOption snapshot
    passengers: int
    is_demo: bool


class BookResult(BaseModel):
    status: str  # CONFIRMED | REJECTED | NOT_FOUND
    supplier_ref: str | None = None
    reason: str | None = None
    amount_minor: int | None = None
    fare_rules: dict[str, Any] = {}
    duplicate: bool = False


class CancelRequest(BaseModel):
    idempotency_key: str = Field(min_length=8)
    client_reference: str
    journey_id: str
    leg_seq: int
    supplier_ref: str | None
    is_demo: bool


class CancelResult(BaseModel):
    status: str  # CANCELLED | CANCEL_REJECTED | NOT_FOUND
    refund_minor: int | None = None
    fee_minor: int | None = None
    reason: str | None = None


class ProviderAdapter:
    id: ClassVar[str]
    mode: ClassVar[Mode | str]
    display_name: ClassVar[str] = ""
    capabilities: ClassVar[Capability] = Capability.NONE
    is_simulated: ClassVar[bool] = False
    default_provenance: ClassVar[Provenance] = Provenance.UNAVAILABLE
    attribution: ClassVar[str | None] = None

    async def search(self, q: LegQuery) -> SearchResult:
        raise CapabilityNotSupported(f"{self.id}: search")

    async def quote(self, option_ref: str, pax: int) -> Quote:
        raise CapabilityNotSupported(f"{self.id}: quote")

    async def availability(self, option_ref: str) -> Availability:
        raise CapabilityNotSupported(f"{self.id}: availability")

    async def book(self, req: BookRequest) -> BookResult:
        raise CapabilityNotSupported(f"{self.id}: book")

    async def get_status(self, idempotency_key: str, supplier_ref: str | None) -> BookResult:
        raise CapabilityNotSupported(f"{self.id}: status")

    async def cancel(self, req: CancelRequest) -> CancelResult:
        raise CapabilityNotSupported(f"{self.id}: cancel")

    def handoff_url(self, option: LegOption) -> str | None:
        return None
