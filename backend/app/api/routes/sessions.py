from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WRITE, Idem, get_db, ip_rate_limit, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.sessions import SessionCreated, SessionOut, SessionPatch
from app.security.idempotency import idempotency_key
from app.services import session_service

router = APIRouter(prefix="/sessions", tags=["sessions"], responses=ERROR_RESPONSES)


@router.post(
    "",
    response_model=SessionCreated,
    status_code=201,
    dependencies=[Depends(ip_rate_limit("ip:sessions", "rl_locations_per_minute"))],
)
async def create_session(request: Request, db: AsyncSession = Depends(get_db)) -> SessionCreated:
    # No session exists yet, so api_idempotency cannot be keyed; the header is still required (rule 7).
    idempotency_key(request)
    return await session_service.create_session(db, request)


@router.get("/me", response_model=SessionOut)
async def get_me(session: AppSession = Depends(require_session)) -> SessionOut:
    return session_service.to_out(session)


@router.patch("/me", response_model=SessionOut, dependencies=[Depends(WRITE)])
async def patch_me(
    patch: SessionPatch,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    return await idem(lambda: session_service.patch_session(db, session, patch))
