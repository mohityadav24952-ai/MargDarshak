"""Planner, search-run and option contracts (§9.4)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.models import TripRequirements
from app.schemas.common import Money, ProvenanceLabel, ProvenanceSetOut


class RequirementsState(BaseModel):
    requirements: TripRequirements
    requirements_version: int
    missing_fields: list[str] = []
    conflicts: list[str] = []
    status: Literal["collecting", "conflict", "ready"]


class SearchSessionOut(BaseModel):
    id: uuid.UUID
    is_demo: bool
    trip_direction: str
    outbound_journey_id: uuid.UUID | None = None
    status: str
    state: RequirementsState
    latest_run_id: uuid.UUID | None = None
    messages: list[dict[str, Any]] = []


class SearchStarted(BaseModel):
    run_id: uuid.UUID
    status: str


class FareClassOut(BaseModel):
    code: str
    price: Money | None = None
    provenance: ProvenanceLabel


class LegOut(BaseModel):
    seq: int
    option_ref: str
    mode: str
    offer_provider_id: str
    service_name: str
    summary: str
    from_loc: str
    to_loc: str
    from_city: str
    to_city: str
    depart_at: datetime | None
    arrive_at: datetime | None
    duration_min: int
    flexible_timing: bool
    price: Money | None
    classes: list[FareClassOut] = []
    attributes: dict[str, Any] | None = None
    provenance: ProvenanceSetOut
    booking_mode: str
    handoff_url: str | None = None
    is_simulated: bool
    overnight: bool
    distance_km: float | None = None


class TransferOut(BaseModel):
    hub: str
    transfer_min: int
    required_buffer_min: int
    gap_min: int
    margin_min: int
    risk: str
    transfer_provenance: ProvenanceLabel
    overnight_layover: bool = False


class CabSuggestionOut(BaseModel):
    """Suggestion only (§4.11): not bookable, ESTIMATED duration and fare range, map directions link."""

    where: Literal["start", "transfer", "end"]
    after_leg_seq: int
    from_loc: str
    to_loc: str
    road_km: float
    duration_min: int
    fare: Money
    provenance: ProvenanceLabel
    map_url: str


class OptionOut(BaseModel):
    id: uuid.UUID
    search_run_id: uuid.UUID
    is_demo: bool
    rank: int
    label: str | None
    cost: Money
    duration_min: int
    transfers: int
    risk_level: str
    depart_at: datetime | None
    arrive_at: datetime | None
    arrive_city_centre_at: datetime | None = None
    legs: list[LegOut]
    connections: list[TransferOut] = []
    provenance_summary: ProvenanceLabel
    contains_simulated: bool
    reasons: list[dict[str, Any]] = []
    derived_from_option_id: uuid.UUID | None = None
    last_mile: list[CabSuggestionOut] = []


class SegmentProgress(BaseModel):
    segment: str
    mode: str
    state: Literal["done", "empty", "not_searched", "running"]
    provenance: ProvenanceLabel | None = None
    count: int = 0
    simulated_count: int = 0
    notes: list[str] = []


class RunOut(BaseModel):
    id: uuid.UUID
    search_session_id: uuid.UUID
    status: Literal["queued", "running", "completed", "failed", "stale"]
    error: str | None = None
    interrupted: bool = False
    progress: list[SegmentProgress] = []
    options: list[OptionOut] = []
    explanation: str | None = None
    stats: dict[str, Any] = {}
    started_at: datetime | None = None
    finished_at: datetime | None = None


class HandoffLink(BaseModel):
    title: str
    url: str


class AlternativeGroup(BaseModel):
    kind: Literal["real", "handoff", "simulated"]
    label: str | None = None
    options: list[LegOut] = []
    links: list[HandoffLink] = []


class AlternativesOut(BaseModel):
    leg_seq: int
    mode: str
    groups: list[AlternativeGroup]
    facets: list[dict[str, Any]] = []
    facets_note: str | None = None
    notes: list[str] = []


class HandoffLinksOut(BaseModel):
    leg_seq: int
    links: list[HandoffLink]
    provenance: ProvenanceLabel = "HANDOFF"
    details: list[dict[str, str]] = []
    note: str | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    intent: Literal["requirements", "policy", "select", "smalltalk"] | None = None


class Citation(BaseModel):
    id: str
    title: str
    publisher: str
    source_url: str
    fetched_at: str
    heading: str
    snippet: str
    note: str


class ChatTurnOut(BaseModel):
    reply: str
    intent: str | None
    citations: list[Citation]
    run_id: uuid.UUID | None
    state: RequirementsState
    llm_available: bool
    used_llm: bool
    pii_removed: list[str]
    messages: list[dict[str, Any]]


class PolicyQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class PolicyAnswer(BaseModel):
    answer: str
    citations: list[Citation]
    mode: str


class SwapLegIn(BaseModel):
    seq: int = Field(ge=1, le=6)
    option_ref: str = Field(min_length=1, max_length=200)


class ViolationOut(BaseModel):
    code: str
    hard: bool
    message: str
    params: dict[str, Any]


class SwapLegOut(BaseModel):
    option: OptionOut | None
    violations: list[ViolationOut]
