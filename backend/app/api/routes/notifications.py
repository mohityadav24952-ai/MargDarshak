from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.api.deps import Idem, get_db, require_session
from app.db_models import AppSession, Notification
from app.errors import NotFound
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import NotificationsOut

router = APIRouter(prefix="/notifications", tags=["notifications"], responses=ERROR_RESPONSES)


@router.get("", response_model=NotificationsOut)
async def list_notifications(
    db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    items = (
        (
            await db.execute(
                select(Notification)
                .where(Notification.session_id == session.id)
                .order_by(Notification.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    unread = (
        await db.execute(
            select(func.count())
            .select_from(Notification)
            .where(Notification.session_id == session.id, Notification.read_at.is_(None))
        )
    ).scalar_one()
    return {"items": items, "unread": unread}


@router.post("/{notification_id}/read", response_model=NotificationsOut)
async def mark_read(
    notification_id: int,
    idem: Idem = Depends(),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    async def work():
        res = await db.execute(
            update(Notification)
            .where(Notification.id == notification_id, Notification.session_id == session.id)
            .values(read_at=clock.now())
        )
        if res.rowcount == 0:
            raise NotFound("Notification not found.")
        await db.commit()
        return await list_notifications(db, session)

    return await idem(work)
