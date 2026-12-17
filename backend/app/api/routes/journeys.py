from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import BOOKING, PROVIDER, WRITE, Idem, get_db, require_session
from app.booking import orchestrator
from app.db_models import AppSession
from app.errors import NotFound, ValidationFailed
from app.repositories import booking as brepo
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import (
    ApprovalOut,
    BookAccepted,
    CalendarOut,
    EventsOut,
    FlightPositionOut,
    HandoffConfirm,
    JourneyCreate,
    JourneyOut,
    JourneySummary,
    ReturnPlanned,
    StayIn,
    TravellersIn,
)
from app.services import (
    approval_service,
    calendar_service,
    itinerary_service,
    journey_service,
    tracking_service,
)

router = APIRouter(prefix="/journeys", tags=["journeys"], responses=ERROR_RESPONSES)


@router.post("", response_model=JourneyOut, status_code=201, dependencies=[Depends(WRITE)])
async def create_journey(
    body: JourneyCreate,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.create(
            db, session, body.option_id, body.hotel.model_dump(mode="json") if body.hotel else None
        )
        return await journey_service.read_model(db, j)

    return await idem(work, 201)


@router.get("", response_model=list[JourneySummary])
async def list_journeys(db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)):
    return await journey_service.list_mine(db, session)


@router.get("/{journey_id}", response_model=JourneyOut)
async def get_journey(
    journey_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    return await journey_service.get(db, session, journey_id)


@router.put("/{journey_id}/travellers", response_model=JourneyOut, dependencies=[Depends(WRITE)])
async def put_travellers(
    journey_id: uuid.UUID,
    body: TravellersIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        return await journey_service.put_travellers(
            db, session, journey_id, [t.model_dump() for t in body.travellers]
        )

    return await idem(work)


@router.post("/{journey_id}/stays", response_model=JourneyOut, status_code=201, dependencies=[Depends(WRITE)])
async def add_stay(
    journey_id: uuid.UUID,
    body: StayIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Add a stay at a stop or the destination (D-035). Not a booking: book it like any other leg."""

    async def work():
        return await journey_service.add_stay(db, session, journey_id, body.model_dump())

    return await idem(work, 201)


@router.put("/{journey_id}/stays/{leg_id}", response_model=JourneyOut, dependencies=[Depends(WRITE)])
async def update_stay(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    body: StayIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Change an unbooked stay's dates, party or property. Booked stays must be cancelled first."""

    async def work():
        return await journey_service.update_stay(db, session, journey_id, leg_id, body.model_dump())

    return await idem(work)


@router.delete("/{journey_id}/stays/{leg_id}", response_model=JourneyOut, dependencies=[Depends(WRITE)])
async def remove_stay(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Remove an unbooked stay. Transport legs are never changed."""

    async def work():
        return await journey_service.remove_stay(db, session, journey_id, leg_id)

    return await idem(work)


@router.post(
    "/{journey_id}/legs/{leg_id}/book",
    response_model=BookAccepted,
    status_code=202,
    dependencies=[Depends(BOOKING)],
)
async def book_leg(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.owned(db, session, journey_id)
        return await orchestrator.book_leg(db, j, leg_id)

    return await idem(work, 202)


@router.post(
    "/{journey_id}/book-all", response_model=BookAccepted, status_code=202, dependencies=[Depends(BOOKING)]
)
async def book_all(
    journey_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.owned(db, session, journey_id)
        return await orchestrator.book_all(db, j)

    return await idem(work, 202)


@router.post(
    "/{journey_id}/legs/{leg_id}/handoff/opened", response_model=JourneyOut, dependencies=[Depends(WRITE)]
)
async def handoff_opened(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.owned(db, session, journey_id)
        await orchestrator.handoff_opened(db, j, leg_id)
        return await journey_service.read_model(db, j)

    return await idem(work)


@router.post(
    "/{journey_id}/legs/{leg_id}/handoff/confirm", response_model=JourneyOut, dependencies=[Depends(WRITE)]
)
async def handoff_confirm(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    body: HandoffConfirm,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.owned(db, session, journey_id)
        await orchestrator.handoff_confirm(db, j, leg_id, body.outcome, body.reference)
        return await journey_service.read_model(db, j)

    return await idem(work)


@router.post(
    "/{journey_id}/legs/{leg_id}/cancel", response_model=ApprovalOut, dependencies=[Depends(BOOKING)]
)
async def cancel_leg(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        j = await journey_service.owned(db, session, journey_id)
        a = await orchestrator.request_cancel(db, j, leg_id)
        return approval_service.out(a, j)

    return await idem(work)


@router.post(
    "/{journey_id}/plan-return",
    response_model=ReturnPlanned,
    status_code=201,
    dependencies=[Depends(BOOKING)],
)
async def plan_return(
    journey_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        return {"search_session_id": await journey_service.plan_return(db, session, journey_id)}

    return await idem(work, 201)


@router.get("/{journey_id}/events", response_model=EventsOut)
async def events(
    journey_id: uuid.UUID,
    after: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    j = await journey_service.owned(db, session, journey_id)
    evs = await brepo.events_after(db, j.id, after)
    return {"events": evs, "next_after": evs[-1].id if evs else after}


@router.get("/{journey_id}/itinerary")
async def itinerary(
    journey_id: uuid.UUID,
    format: str = Query("json", pattern="^(json|ics)$"),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    j = await journey_service.owned(db, session, journey_id)
    data = await itinerary_service.build(db, j)
    if format == "ics":
        return Response(
            itinerary_service.to_ics(data),
            media_type="text/calendar",
            headers={"Content-Disposition": f'attachment; filename="margdarshak-{j.id}.ics"'},
        )
    return data


@router.get("/{journey_id}/calendar", response_model=CalendarOut)
async def calendar(
    journey_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Confirmed tickets as calendar events (Google Calendar links) and the legs left out, with reasons (D-027)."""
    j = await journey_service.owned(db, session, journey_id)
    return await calendar_service.calendar(db, j)


@router.get("/{journey_id}/calendar.ics", response_class=Response)
async def calendar_ics(
    journey_id: uuid.UUID,
    leg: uuid.UUID | None = Query(None, description="One confirmed leg; omit for every confirmed leg."),
    reminder: list[int] = Query(default=[], description="Minutes before departure; up to 3 allowed values."),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """.ics of confirmed tickets only, with the chosen reminders. Re-importing updates events (UID = leg id)."""
    if len(reminder) > 3 or any(m not in calendar_service.ALLOWED_REMINDERS for m in reminder):
        raise ValidationFailed("Choose up to 3 reminders from the offered times.")
    j = await journey_service.owned(db, session, journey_id)
    evs = (await calendar_service.events(db, j))["events"]
    if leg is not None:
        evs = [e for e in evs if e["leg_id"] == leg]
        if not evs:
            raise NotFound("That leg is not a confirmed ticket.")
    if not evs:
        raise NotFound("No confirmed tickets to add yet.")
    name = f"margdarshak-{j.id}{'-leg-' + str(evs[0]['seq']) if leg else ''}.ics"
    return Response(
        calendar_service.to_ics(evs, reminder),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get(
    "/{journey_id}/legs/{leg_id}/flight-position",
    response_model=FlightPositionOut,
    dependencies=[Depends(PROVIDER)],
)
async def flight_position(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Live aircraft position from OpenSky for a flight leg, inside its flight window only (D-027)."""
    j = await journey_service.owned(db, session, journey_id)
    return await tracking_service.flight_position(db, j, leg_id)
