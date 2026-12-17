from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm.router import get_router
from app.api.deps import Idem, get_db, rate_limit, require_session
from app.db_models import AppSession
from app.schemas.common import ERROR_RESPONSES
from app.schemas.search import PolicyAnswer, PolicyQuestion
from app.services import planner_service

router = APIRouter(prefix="/assist", tags=["assist"], responses=ERROR_RESPONSES)


@router.post(
    "/policy",
    response_model=PolicyAnswer,
    dependencies=[
        Depends(rate_limit("policy", "rl_chat_per_10min", 600)),
        Depends(rate_limit("policy_hour", "rl_policy_per_hour", 3600)),
    ],
)
async def policy(
    body: PolicyQuestion,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        out = await planner_service.policy_answer(db, get_router(), body.question)
        return {"answer": out["answer"], "citations": out["citations"], "mode": out["mode"]}

    return await idem(work)
