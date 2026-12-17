from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WRITE, Idem, get_db, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import ApprovalOut, Decision
from app.services import approval_service

router = APIRouter(prefix="/approvals", tags=["approvals"], responses=ERROR_RESPONSES)


@router.get("/{approval_id}", response_model=ApprovalOut)
async def get_approval(
    approval_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    return await approval_service.get(db, session, approval_id)


@router.post("/{approval_id}/decision", response_model=ApprovalOut, dependencies=[Depends(WRITE)])
async def decide(
    approval_id: uuid.UUID,
    body: Decision,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        return await approval_service.decide(db, session, approval_id, body.decision, body.payload_hash)

    return await idem(work)
