from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import BOOKING, Idem, get_db, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import ChooseOption, ChooseOut, RecoveryOut
from app.services import recovery_service

router = APIRouter(prefix="/recovery", tags=["recovery"], responses=ERROR_RESPONSES)


@router.get("/{case_id}", response_model=RecoveryOut)
async def get_case(
    case_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    return await recovery_service.read(db, session.id, case_id)


@router.post("/{case_id}/choose", response_model=ChooseOut, dependencies=[Depends(BOOKING)])
async def choose(
    case_id: uuid.UUID,
    body: ChooseOption,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        return await recovery_service.choose(db, session.id, case_id, body.option_id)

    return await idem(work)
