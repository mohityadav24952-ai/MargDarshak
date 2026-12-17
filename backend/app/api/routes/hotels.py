from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PROVIDER, get_db, require_session
from app.db_models import AppSession, Location
from app.errors import NotFound
from app.schemas.common import ERROR_RESPONSES
from app.schemas.journeys import HotelOffersOut, HotelSearchOut
from app.services import hotel_service

router = APIRouter(prefix="/hotels", tags=["hotels"], responses=ERROR_RESPONSES)


@router.get("/search", response_model=HotelSearchOut, dependencies=[Depends(PROVIDER)])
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


@router.get("/offers", response_model=HotelOffersOut, dependencies=[Depends(PROVIDER)])
async def offers(
    city_id: str = Query(max_length=80),
    check_in: date = Query(),
    check_out: date = Query(),
    adults: int = Query(2, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
    session: AppSession = Depends(require_session),
):
    """Live hotel prices from Google Hotels via SerpApi (D-036). Real data in both modes; never simulated."""
    city = await db.get(Location, city_id)
    if city is None:
        raise NotFound("City not found.")
    return await hotel_service.offers(city_id, city.name, check_in, check_out, adults)
