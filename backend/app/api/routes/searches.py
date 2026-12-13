from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.search import RunOut
from app.services import search_service

router = APIRouter(prefix="/searches", tags=["searches"], responses=ERROR_RESPONSES)


@router.get("/{run_id}", response_model=RunOut)
async def get_run(
    run_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    return await search_service.get_run(db, session, run_id)
