"""Bookings, booking_events and notifications helpers (written in the caller's transaction)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import Booking, BookingEvent, Notification


async def add_event(
    db: AsyncSession,
    journey_id: uuid.UUID,
    type: str,
    actor: str,
    *,
    leg_id: uuid.UUID | None = None,
    booking_id: uuid.UUID | None = None,
    saga_id: uuid.UUID | None = None,
    saga_step_id: uuid.UUID | None = None,
    from_status: str | None = None,
    to_status: str | None = None,
    payload: dict[str, Any] | None = None,
) -> BookingEvent:
    ev = BookingEvent(
        journey_id=journey_id,
        leg_id=leg_id,
        booking_id=booking_id,
        saga_id=saga_id,
        saga_step_id=saga_step_id,
        type=type,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        payload=payload or {},
        created_at=clock.now(),
    )
    db.add(ev)
    await db.flush()
    return ev


async def events_after(
    db: AsyncSession, journey_id: uuid.UUID, after: int, limit: int = 200
) -> list[BookingEvent]:
    return list(
        (
            await db.execute(
                select(BookingEvent)
                .where(BookingEvent.journey_id == journey_id, BookingEvent.id > after)
                .order_by(BookingEvent.id)
                .limit(limit)
            )
        ).scalars()
    )


async def next_attempt_no(db: AsyncSession, leg_id: uuid.UUID) -> int:
    n = (await db.execute(select(func.max(Booking.attempt_no)).where(Booking.leg_id == leg_id))).scalar_one()
    return (n or 0) + 1


async def get(db: AsyncSession, booking_id: uuid.UUID) -> Booking | None:
    return await db.get(Booking, booking_id)


async def by_supplier_ref(db: AsyncSession, leg_id: uuid.UUID, supplier_ref: str) -> Booking | None:
    return (
        await db.execute(
            select(Booking).where(Booking.leg_id == leg_id, Booking.supplier_ref == supplier_ref)
        )
    ).scalar_one_or_none()


def notify(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    journey_id: uuid.UUID | None,
    kind: str,
    severity: str,
    title: str,
    body: str,
    is_demo: bool,
) -> None:
    """In-app notification row (§9.3). Demo notifications carry is_demo so the UI shows the Simulation label."""
    db.add(
        Notification(
            session_id=session_id,
            journey_id=journey_id,
            kind=kind,
            severity=severity,
            title=title,
            body=body,
            is_demo=is_demo,
            created_at=clock.now(),
        )
    )
