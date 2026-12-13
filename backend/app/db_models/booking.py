from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db_models.base import Base, ts_now


class JourneyLeg(Base):
    __tablename__ = "journey_legs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    is_demo: Mapped[bool] = mapped_column(Boolean)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(Text)
    offer_provider_id: Mapped[str] = mapped_column(Text, ForeignKey("providers.id"))
    offer_snapshot: Mapped[dict[str, Any]]
    from_location_id: Mapped[str | None] = mapped_column(Text, ForeignKey("locations.id"))
    to_location_id: Mapped[str | None] = mapped_column(Text, ForeignKey("locations.id"))
    depart_at: Mapped[datetime | None]
    arrive_at: Mapped[datetime | None]
    price_min_minor: Mapped[int | None] = mapped_column(BigInteger)
    price_max_minor: Mapped[int | None] = mapped_column(BigInteger)
    provenance: Mapped[dict[str, Any]]
    booking_mode: Mapped[str] = mapped_column(Text)
    handoff_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    active_booking_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("bookings.id", use_alter=True, name="legs_active_booking_fk")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    replaced_by_leg_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("journey_legs.id"))
    version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = ts_now()


class LegDependency(Base):
    __tablename__ = "leg_dependencies"
    upstream_leg_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("journey_legs.id", ondelete="CASCADE"), primary_key=True
    )
    downstream_leg_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("journey_legs.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(Text)
    hub_location_id: Mapped[str | None] = mapped_column(Text, ForeignKey("locations.id"))
    min_buffer_min: Mapped[int] = mapped_column(Integer)


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    leg_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journey_legs.id", ondelete="CASCADE"))
    attempt_no: Mapped[int] = mapped_column(Integer)
    executor_provider_id: Mapped[str | None] = mapped_column(Text, ForeignKey("providers.id"))
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True)
    status: Mapped[str] = mapped_column(Text)
    confirmation_source: Mapped[str | None] = mapped_column(Text)
    supplier_ref: Mapped[str | None] = mapped_column(Text)
    amount_minor: Mapped[int | None] = mapped_column(BigInteger)
    price_basis: Mapped[dict[str, Any]] = mapped_column(default=dict)
    fare_rules: Mapped[dict[str, Any]] = mapped_column(default=dict)
    last_error: Mapped[dict[str, Any] | None]
    requested_at: Mapped[datetime] = ts_now()
    confirmed_at: Mapped[datetime | None]
    cancelled_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(Integer, default=0)


class SagaExecution(Base):
    __tablename__ = "saga_executions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    trigger: Mapped[dict[str, Any]] = mapped_column(default=dict)
    version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_now()


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    saga_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("saga_executions.id"))
    kind: Mapped[str] = mapped_column(Text)
    summary: Mapped[dict[str, Any]]
    payload_hash: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime]
    decided_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = ts_now()


class SagaStep(Base):
    __tablename__ = "saga_steps"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    saga_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("saga_executions.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    leg_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("journey_legs.id"))
    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bookings.id"))
    is_compensation: Mapped[bool] = mapped_column(Boolean, default=False)
    compensates_step_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("saga_steps.id"))
    approval_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("approvals.id"))
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True)
    status: Mapped[str] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    next_attempt_at: Mapped[datetime] = ts_now()
    lease_until: Mapped[datetime | None]
    result: Mapped[dict[str, Any] | None]
    error: Mapped[dict[str, Any] | None]
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_now()


class BookingEvent(Base):
    __tablename__ = "booking_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    leg_id: Mapped[uuid.UUID | None]
    booking_id: Mapped[uuid.UUID | None]
    saga_id: Mapped[uuid.UUID | None]
    saga_step_id: Mapped[uuid.UUID | None]
    type: Mapped[str] = mapped_column(Text)
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = ts_now()


class RecoveryCase(Base):
    __tablename__ = "recovery_cases"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    saga_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("saga_executions.id"))
    trigger_event_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("booking_events.id"))
    status: Mapped[str] = mapped_column(Text)
    options: Mapped[list[Any]] = mapped_column(default=list)
    options_generated_at: Mapped[datetime | None]
    recommendation_text: Mapped[str | None] = mapped_column(Text)
    chosen_option_id: Mapped[str | None] = mapped_column(Text)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("approvals.id"))
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_now()
