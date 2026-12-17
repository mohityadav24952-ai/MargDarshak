from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PROVIDER, Idem, get_db, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.search import AlternativesOut, HandoffLinksOut, OptionOut, SwapLegIn, SwapLegOut
from app.services import search_service

router = APIRouter(prefix="/options", tags=["options"], responses=ERROR_RESPONSES)


@router.get("/{option_id}", response_model=OptionOut)
async def get_option(
    option_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    row, _run, ss = await search_service.get_option(db, session, option_id)
    return await search_service.option_detail(db, row, ss.is_demo)


@router.get(
    "/{option_id}/legs/{seq}/alternatives", response_model=AlternativesOut, dependencies=[Depends(PROVIDER)]
)
async def alternatives(
    option_id: uuid.UUID,
    seq: int,
    filters: str | None = Query(None, max_length=300, description="e.g. ac:true;seat_types:sleeper,seater"),
    sort: Literal["departure", "duration", "price", "seats"] = "departure",
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    row, run, ss = await search_service.get_option(db, session, option_id)
    return await search_service.alternatives(db, row, ss, run, seq, filters, sort)


@router.post(
    "/{option_id}/legs/{seq}/handoff-link", response_model=HandoffLinksOut, dependencies=[Depends(PROVIDER)]
)
async def handoff_link(
    option_id: uuid.UUID,
    seq: int,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        row, _run, _ss = await search_service.get_option(db, session, option_id)
        return await search_service.handoff_links(row, seq)

    return await idem(work)


@router.post("/{option_id}/swap-leg", response_model=SwapLegOut, dependencies=[Depends(PROVIDER)])
async def swap_leg(
    option_id: uuid.UUID,
    body: SwapLegIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        row, run, ss = await search_service.get_option(db, session, option_id)
        return await search_service.swap_leg(db, row, ss, run, body.seq, body.option_ref)

    return await idem(work)
