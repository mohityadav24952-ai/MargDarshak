"""Journeys, legs, dependencies, travellers, approvals, recovery-case lookups."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import (
    Approval,
    Booking,
    Journey,
    JourneyLeg,
    JourneyTraveller,
    LegDependency,
    RecoveryCase,
)


async def get_owned(db: AsyncSession, journey_id: uuid.UUID, session_id: uuid.UUID) -> Journey | None:
    return (
        await db.execute(select(Journey).where(Journey.id == journey_id, Journey.session_id == session_id))
    ).scalar_one_or_none()


async def list_owned(db: AsyncSession, session_id: uuid.UUID, limit: int = 50) -> list[Journey]:
    return list(
        (
            await db.execute(
                select(Journey)
                .where(Journey.session_id == session_id)
                .order_by(Journey.created_at.desc())
                .limit(limit)
            )
        ).scalars()
    )


async def children(db: AsyncSession, journey_id: uuid.UUID) -> list[Journey]:
    return list((await db.execute(select(Journey).where(Journey.parent_journey_id == journey_id))).scalars())


async def legs(db: AsyncSession, journey_id: uuid.UUID, active_only: bool = False) -> list[JourneyLeg]:
    stmt = select(JourneyLeg).where(JourneyLeg.journey_id == journey_id)
    if active_only:
        stmt = stmt.where(JourneyLeg.is_active.is_(True))
    return list((await db.execute(stmt.order_by(JourneyLeg.seq, JourneyLeg.created_at))).scalars())


async def leg(db: AsyncSession, leg_id: uuid.UUID, journey_id: uuid.UUID | None = None) -> JourneyLeg | None:
    stmt = select(JourneyLeg).where(JourneyLeg.id == leg_id)
    if journey_id:
        stmt = stmt.where(JourneyLeg.journey_id == journey_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def dependencies(db: AsyncSession, leg_ids: list[uuid.UUID]) -> list[LegDependency]:
    if not leg_ids:
        return []
    return list(
        (
            await db.execute(
                select(LegDependency).where(
                    LegDependency.upstream_leg_id.in_(leg_ids) | LegDependency.downstream_leg_id.in_(leg_ids)
                )
            )
        ).scalars()
    )


async def travellers(db: AsyncSession, journey_id: uuid.UUID) -> list[JourneyTraveller]:
    return list(
        (
            await db.execute(
                select(JourneyTraveller)
                .where(JourneyTraveller.journey_id == journey_id)
                .order_by(JourneyTraveller.idx)
            )
        ).scalars()
    )


async def replace_travellers(db: AsyncSession, journey_id: uuid.UUID, rows: list[JourneyTraveller]) -> None:
    await db.execute(delete(JourneyTraveller).where(JourneyTraveller.journey_id == journey_id))
    for r in rows:
        db.add(r)


async def bookings_for_legs(db: AsyncSession, leg_ids: list[uuid.UUID]) -> list[Booking]:
    if not leg_ids:
        return []
    return list(
        (
            await db.execute(
                select(Booking).where(Booking.leg_id.in_(leg_ids)).order_by(Booking.requested_at)
            )
        ).scalars()
    )


async def pending_approvals(db: AsyncSession, journey_id: uuid.UUID) -> list[Approval]:
    return list(
        (
            await db.execute(
                select(Approval).where(Approval.journey_id == journey_id, Approval.status == "PENDING")
            )
        ).scalars()
    )


async def approval_owned(
    db: AsyncSession, approval_id: uuid.UUID, session_id: uuid.UUID
) -> tuple[Approval, Journey] | None:
    row = (
        await db.execute(
            select(Approval, Journey)
            .join(Journey, Journey.id == Approval.journey_id)
            .where(Approval.id == approval_id, Journey.session_id == session_id)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def open_case(db: AsyncSession, journey_id: uuid.UUID) -> RecoveryCase | None:
    return (
        await db.execute(
            select(RecoveryCase).where(
                RecoveryCase.journey_id == journey_id, RecoveryCase.status.not_in(("RESOLVED", "ABANDONED"))
            )
        )
    ).scalar_one_or_none()


async def set_leg_status(
    db: AsyncSession, leg_id: uuid.UUID, expected_version: int, new_status: str, **values
) -> bool:
    """Optimistic-lock update (§6.2): WHERE id AND version; returns False when another writer won."""
    res = await db.execute(
        update(JourneyLeg)
        .where(JourneyLeg.id == leg_id, JourneyLeg.version == expected_version)
        .values(status=new_status, version=JourneyLeg.version + 1, **values)
        .execution_options(synchronize_session="fetch")
    )
    return res.rowcount == 1


async def touch_journey(db: AsyncSession, j: Journey, status: str, now: datetime) -> None:
    if j.status != status:
        j.status = status
        j.version += 1
    j.updated_at = now
