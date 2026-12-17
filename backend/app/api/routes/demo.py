from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WRITE, Idem, demo_only, get_db
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import FaultIn, JourneyOut, ScenarioOut
from app.services import demo_service, journey_service

router = APIRouter(prefix="/demo", tags=["demo"], responses=ERROR_RESPONSES)


@router.get("/scenarios", response_model=list[ScenarioOut])
async def scenarios(db: AsyncSession = Depends(get_db), session: AppSession = Depends(demo_only)):
    return await demo_service.list_scenarios(db)


@router.post(
    "/scenarios/{scenario_id}/start",
    response_model=JourneyOut,
    status_code=201,
    dependencies=[Depends(WRITE)],
)
async def start(
    scenario_id: str,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(demo_only),
):
    async def work():
        j = await demo_service.start_scenario(db, session, scenario_id)
        return await journey_service.read_model(db, j)

    return await idem(work, 201)


@router.post("/journeys/{journey_id}/faults", response_model=JourneyOut, dependencies=[Depends(WRITE)])
async def arm_fault(
    journey_id: uuid.UUID,
    body: FaultIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(demo_only),
):
    async def work():
        j = await demo_service.owned_demo(db, session, journey_id)
        await demo_service.arm(
            db, j, body.leg_seq, body.operation, body.fault_type, body.params, body.uses, body.due_in_minutes
        )
        return await journey_service.read_model(db, j)

    return await idem(work)


@router.post(
    "/journeys/{journey_id}/legs/{leg_id}/disrupt", response_model=JourneyOut, dependencies=[Depends(WRITE)]
)
async def disrupt(
    journey_id: uuid.UUID,
    leg_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(demo_only),
):
    async def work():
        j = await demo_service.owned_demo(db, session, journey_id)
        await demo_service.disrupt_now(db, j, leg_id)
        return await journey_service.read_model(db, j)

    return await idem(work)


@router.post("/reset", dependencies=[Depends(WRITE)])
async def reset(
    idem: Idem = Depends(), db: AsyncSession = Depends(get_db), session: AppSession = Depends(demo_only)
):
    async def work():
        return {"deleted_journeys": await demo_service.reset(db, session)}

    return await idem(work)
