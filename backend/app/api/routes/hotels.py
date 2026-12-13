from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_session
from app.db_models import AppSession, Location
from app.errors import NotFound
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import HotelSearchOut
from app.services import hotel_service

router = APIRouter(prefix="/hotels", tags=["hotels"], responses=ERROR_RESPONSES)


@router.get("/search", response_model=HotelSearchOut)
async def search(
    city_id: str = Query(max_length=80),
    check_in: date = Query(),
    check_out: date = Query(),
    kind: str | None = Query(None, pattern="^(hotel|guest_house|hostel|motel|apartment)$"),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    city = await db.get(Location, city_id)
    if city is None:
        raise NotFound("City not found.")
    return await hotel_service.search(city_id, city.name, check_in, check_out, kind, session.demo_mode)
