"""Shared response models: errors, money, provenance (§5.5, §9.4)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

ProvenanceLabel = Literal["LIVE", "CACHED", "STATIC", "ESTIMATED", "SIMULATED", "HANDOFF", "UNAVAILABLE"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Money(BaseModel):
    min_minor: int
    max_minor: int
    currency: Literal["INR"] = "INR"


class ProvenanceTagOut(BaseModel):
    label: ProvenanceLabel
    source: str | None = None
    fetched_at: datetime | None = None
    expires_at: datetime | None = None
    note: str | None = None


class ProvenanceSetOut(BaseModel):
    schedule: ProvenanceTagOut
    price: ProvenanceTagOut
    availability: ProvenanceTagOut
    booking: ProvenanceTagOut


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 412, 422, 429, 503)
}
