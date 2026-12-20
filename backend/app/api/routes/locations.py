from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, ip_rate_limit
from app.schemas.common import ERROR_RESPONSES
from app.schemas.locations import LocationDetail, LocationKind, LocationSearchResponse
from app.services import location_service

router = APIRouter(
    prefix="/locations",
    tags=["locations"],
    responses=ERROR_RESPONSES,
    dependencies=[Depends(ip_rate_limit("ip:locations", "rl_locations_per_minute"))],
)


@router.get("/search", response_model=LocationSearchResponse)
async def search(
    response: Response,
    q: Annotated[str, Query(min_length=1, max_length=64)],
    kinds: Annotated[list[LocationKind] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
    db: AsyncSession = Depends(get_db),
) -> LocationSearchResponse:
    response.headers["Cache-Control"] = "public, max-age=3600"  # D-041: reference data, same for everyone
    return LocationSearchResponse(items=await location_service.search(db, q.strip(), kinds, limit))


@router.get("/{location_id}", response_model=LocationDetail)
async def detail(
    response: Response,
    location_id: Annotated[str, Path(max_length=80, pattern=r"^[a-z]+:[A-Za-z0-9_.\-/]+$")],
    db: AsyncSession = Depends(get_db),
) -> LocationDetail:
    response.headers["Cache-Control"] = "public, max-age=86400"  # D-041
    return await location_service.detail(db, location_id)
