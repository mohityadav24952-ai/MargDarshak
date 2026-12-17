from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.api.deps import WRITE, Idem, get_db, require_session
from app.db_models import AppSession, Notification
from app.errors import NotFound
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import NotificationsOut

router = APIRouter(prefix="/notifications", tags=["notifications"], responses=ERROR_RESPONSES)


@router.get("", response_model=NotificationsOut)
async def list_notifications(
    db: AsyncSession = Depends(get_db), session: AppSession = Depends(require_session)
):
    # One round trip (D-025): the unread count rides along as a scalar subquery of the same statement.
    unread_sq = (
        select(func.count())
        .select_from(Notification)
        .where(Notification.session_id == session.id, Notification.read_at.is_(None))
        .scalar_subquery()
    )
    rows = (
        await db.execute(
            select(Notification, unread_sq)
            .where(Notification.session_id == session.id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    ).all()
    items = [r[0] for r in rows]
    unread = int(rows[0][1]) if rows else 0
    return {"items": items, "unread": unread}


@router.post("/{notification_id}/read", response_model=NotificationsOut, dependencies=[Depends(WRITE)])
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
