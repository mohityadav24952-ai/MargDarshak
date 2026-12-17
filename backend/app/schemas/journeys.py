"""Journey, booking, approval, recovery, hotel, notification and demo contracts (§9.4)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import StrictModel


class HotelChoice(StrictModel):
    hotel_id: str = Field(max_length=120)
    room_offer_ref: str | None = Field(None, max_length=64)
    check_in: date | None = None
    check_out: date | None = None
    nights: int | None = Field(None, ge=1, le=30)


class StayIn(StrictModel):
    """A stay added to an existing journey (D-035): at a stop or the destination, with or without a mapped property."""

    city_id: str = Field(max_length=80)
    check_in: date
    check_out: date
    guests: int = Field(1, ge=1, le=20)
    rooms: int = Field(1, ge=1, le=10)
    hotel_id: str | None = Field(None, max_length=120)
    room_offer_ref: str | None = Field(None, max_length=64)


class JourneyCreate(StrictModel):
    option_id: uuid.UUID
    hotel: HotelChoice | None = None


class TravellerIn(StrictModel):
    full_name: str = Field(min_length=1, max_length=120)
    age: int | None = Field(None, ge=0, le=120)
    traveller_type: Literal["adult", "child", "infant"] = "adult"


class TravellersIn(StrictModel):
    travellers: list[TravellerIn] = Field(min_length=1, max_length=9)


class HandoffConfirm(StrictModel):
    outcome: Literal["booked", "not_booked", "cancelled"]
    reference: str | None = Field(None, max_length=64)


class Decision(StrictModel):
    decision: Literal["approve", "reject"]
    payload_hash: str = Field(min_length=64, max_length=64)


class ChooseOption(StrictModel):
    option_id: str = Field(max_length=40)


class BookingOut(BaseModel):
    id: uuid.UUID
    attempt_no: int
    status: str
    executor_provider_id: str | None
    confirmation_source: str | None
    supplier_ref: str | None
    amount_minor: int | None
    price_basis: dict[str, Any]
    confirmed_at: datetime | None
    cancelled_at: datetime | None
    is_demo_booking: bool


class HandoffDetailOut(BaseModel):
    label: str
    value: str


class HandoffLinkOut(BaseModel):
    title: str
    url: str


class HandoffCardOut(BaseModel):
    """D-029: what to enter on the provider's site to book exactly this leg. Never a booking or availability."""

    links: list[HandoffLinkOut] = []
    details: list[HandoffDetailOut] = []
    note: str | None = None


class JourneyLegOut(BaseModel):
    id: uuid.UUID
    seq: int
    kind: str
    mode: str
    status: str
    booking_mode: str
    offer_provider_id: str
    service_name: str | None
    from_location_id: str | None
    to_location_id: str | None
    from_city: str | None
    to_city: str | None
    depart_at: datetime | None
    arrive_at: datetime | None
    price_min_minor: int | None
    price_max_minor: int | None
    provenance: dict[str, Any]
    handoff_url: str | None
    handoff: HandoffCardOut | None = None
    is_active: bool
    replaced_by_leg_id: uuid.UUID | None
    is_simulated: bool
    property: dict[str, Any] | None = None
    room: dict[str, Any] | None = None
    party: dict[str, int] | None = None
    active_booking: BookingOut | None
    actions: list[str]
    version: int


class DependencyOut(BaseModel):
    upstream: uuid.UUID
    downstream: uuid.UUID
    kind: str
    min_buffer_min: int
    margin_min: int | None


class SagaRef(BaseModel):
    id: uuid.UUID
    kind: str
    status: str


class ApprovalRef(BaseModel):
    id: uuid.UUID
    kind: str
    expires_at: datetime


class TravellerSummary(BaseModel):
    idx: int
    traveller_type: str
    has_name: bool


class JourneyOut(BaseModel):
    id: uuid.UUID
    is_demo: bool
    title: str
    status: str
    version: int
    origin_id: str
    destination_id: str
    start_at: datetime | None
    end_at: datetime | None
    passengers: int
    parent_journey_id: uuid.UUID | None
    source_option_id: uuid.UUID | None
    created_at: datetime
    travellers_complete: bool
    travellers: list[TravellerSummary]
    legs: list[JourneyLegOut]
    dependencies: list[DependencyOut]
    active_saga: SagaRef | None
    open_recovery_case_id: uuid.UUID | None
    pending_approvals: list[ApprovalRef]
    can_book_all: bool


class JourneySummary(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    is_demo: bool
    start_at: datetime | None
    end_at: datetime | None
    passengers: int
    parent_journey_id: uuid.UUID | None
    created_at: datetime


class BookAccepted(BaseModel):
    leg_id: uuid.UUID | None = None
    status: str | None = None
    saga_id: uuid.UUID | None = None
    handoff_url: str | None = None
    steps: int | None = None


class EventOut(BaseModel):
    id: int
    type: str
    actor: str
    leg_id: uuid.UUID | None
    booking_id: uuid.UUID | None
    saga_id: uuid.UUID | None
    from_status: str | None
    to_status: str | None
    payload: dict[str, Any]
    created_at: datetime


class EventsOut(BaseModel):
    events: list[EventOut]
    next_after: int


class ApprovalOut(BaseModel):
    id: uuid.UUID
    journey_id: uuid.UUID
    kind: str
    status: str
    summary: dict[str, Any]
    payload_hash: str
    expires_at: datetime
    decided_at: datetime | None
    saga_id: uuid.UUID | None
    is_demo: bool


class RecoveryOut(BaseModel):
    id: uuid.UUID
    journey_id: uuid.UUID
    is_demo: bool
    status: str
    options_generated_at: datetime | None
    trigger: dict[str, Any] | None
    options: list[dict[str, Any]]
    recommended_option_id: str | None
    explanation: str | None
    chosen_option_id: str | None
    approval_id: uuid.UUID | None
    saga_id: uuid.UUID | None


class ChooseOut(BaseModel):
    status: str
    approval_id: uuid.UUID | None
    saga_id: uuid.UUID | None


class HotelSearchOut(BaseModel):
    city_id: str
    check_in: date
    check_out: date
    is_demo: bool
    attribution: str | None
    properties: list[dict[str, Any]]
    note: str | None


class HotelOffersOut(BaseModel):
    city_id: str
    check_in: date
    check_out: date
    adults: int
    source: str
    search_url: str
    label: str
    fetched_at: datetime | None
    reason: str | None
    offers: list[dict[str, Any]]


class NotificationOut(BaseModel):
    id: int
    journey_id: uuid.UUID | None
    kind: str
    severity: str
    title: str
    body: str
    is_demo: bool
    read_at: datetime | None
    created_at: datetime


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread: int


class ScenarioOut(BaseModel):
    id: str
    title: str
    description: str
    origin_id: str | None = None
    destination_id: str | None = None


class FaultIn(StrictModel):
    fault_type: Literal[
        "REJECT",
        "TIMEOUT_THEN_CONFIRM",
        "TIMEOUT_THEN_FAIL",
        "DUPLICATE_CONFIRM",
        "CANCEL_FAIL",
        "PRICE_CHANGED",
        "DISRUPT_AFTER_CONFIRM",
    ]
    leg_seq: int = Field(ge=1, le=20)
    operation: Literal["book", "cancel", "quote", "disrupt"] = "book"
    uses: int = Field(1, ge=1, le=5)
    params: dict[str, Any] = {}
    due_in_minutes: int | None = Field(None, ge=0, le=1440)


class ReturnPlanned(BaseModel):
    search_session_id: uuid.UUID


class CalendarEventOut(BaseModel):
    """One confirmed ticket as a calendar event (D-027)."""

    leg_id: uuid.UUID
    seq: int
    mode: str
    title: str
    start: datetime
    end: datetime
    location: str
    details: str
    overnight: bool
    is_demo_booking: bool
    booking_ref: str | None
    google_url: str


class CalendarLeftOut(BaseModel):
    leg_id: uuid.UUID
    seq: int
    title: str
    reason: str


class WholeJourneyEventOut(BaseModel):
    title: str
    start: datetime
    end: datetime
    location: str
    details: str
    google_url: str


class CalendarOut(BaseModel):
    journey_id: uuid.UUID
    is_demo: bool
    events: list[CalendarEventOut]
    left_out: list[CalendarLeftOut]
    whole_journey: WholeJourneyEventOut | None
    all_confirmed: bool
    reminder_choices: list[int]
    default_reminders: list[int]


class AircraftPositionOut(BaseModel):
    lat: float
    lon: float
    altitude_m: float | None
    ground_speed_kmh: int | None
    track_deg: float | None
    on_ground: bool


class FlightPositionOut(BaseModel):
    """Live aircraft position for a flight leg, or the honest reason there is none (D-027)."""

    leg_id: uuid.UUID
    status: Literal["live", "not_matched", "outside_window", "unavailable", "unsupported"]
    flight_number: str | None
    callsign: str | None
    position: AircraftPositionOut | None
    last_contact: datetime | None
    checked_at: datetime
    next_check_s: int
    provenance: dict[str, Any]
    note: str
    attribution: str
