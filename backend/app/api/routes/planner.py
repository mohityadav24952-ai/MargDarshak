from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WRITE, Idem, get_db, rate_limit, require_session
from app.db_models import AppSession
from app.domain.models import TripRequirements
from app.schemas.common import ERROR_RESPONSES
from app.schemas.search import ChatTurnOut, MessageIn, RequirementsState, SearchSessionOut, SearchStarted
from app.services import planner_service, search_service

router = APIRouter(prefix="/planner/sessions", tags=["planner"], responses=ERROR_RESPONSES)


@router.post("", response_model=SearchSessionOut, status_code=201, dependencies=[Depends(WRITE)])
async def create(
    idem: Idem = Depends(), db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    async def work():
        ss = await search_service.create_search_session(db, session)
        out = await search_service.session_out(db, ss)
        await db.commit()
        return out

    return await idem(work, 201)


@router.get("/{ss_id}", response_model=SearchSessionOut)
async def get(
    ss_id: uuid.UUID, db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    ss = await search_service.owned(db, session, ss_id)
    return await search_service.session_out(db, ss)


@router.put("/{ss_id}/requirements", response_model=RequirementsState, dependencies=[Depends(WRITE)])
async def put_requirements(
    ss_id: uuid.UUID,
    body: TripRequirements,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        ss = await search_service.owned(db, session, ss_id)
        state = await search_service.put_requirements(db, ss, body)
        await db.commit()
        return state

    return await idem(work)


@router.post(
    "/{ss_id}/search",
    response_model=SearchStarted,
    status_code=202,
    dependencies=[
        Depends(rate_limit("search", "rl_search_per_10min", 600)),
        Depends(rate_limit("search_day", "rl_search_ip_per_day", 86400, per="ip")),
    ],
)
async def start_search(
    ss_id: uuid.UUID,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        ss = await search_service.owned(db, session, ss_id)
        return await search_service.start_search(db, ss)

    return await idem(work, 202)


@router.post(
    "/{ss_id}/messages",
    response_model=ChatTurnOut,
    dependencies=[
        Depends(rate_limit("chat", "rl_chat_per_10min", 600)),
        Depends(rate_limit("chat_day", "rl_chat_per_day", 86400)),
    ],
)
async def message(
    ss_id: uuid.UUID,
    body: MessageIn,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        ss = await search_service.owned(db, session, ss_id)
        return await planner_service.turn(db, ss, body.text, body.intent)

    return await idem(work)
