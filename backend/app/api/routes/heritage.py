from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, ip_rate_limit
from app.schemas.common import ERROR_RESPONSES
from app.schemas.heritage import HeritageBackdropResponse
from app.services import heritage_service

router = APIRouter(
    prefix="/heritage",
    tags=["heritage"],
    responses=ERROR_RESPONSES,
    dependencies=[Depends(ip_rate_limit("ip:locations", "rl_locations_per_minute"))],
)
LOC_ID = r"^[a-z]+:[A-Za-z0-9_.\-/]+$"


@router.get("/backdrops", response_model=HeritageBackdropResponse)
async def backdrops(
    response: Response,
    destination_id: Annotated[str, Query(max_length=80, pattern=LOC_ID)],
    origin_id: Annotated[str | None, Query(max_length=80, pattern=LOC_ID)] = None,
    via: Annotated[list[str] | None, Query(max_length=6)] = None,
    variant: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    seen: Annotated[list[str] | None, Query(max_length=20)] = None,
    seen_sites: Annotated[list[str] | None, Query(max_length=20)] = None,
    limit: Annotated[int, Query(ge=1, le=5)] = 3,
    db: AsyncSession = Depends(get_db),
) -> HeritageBackdropResponse:
    """Journey-related heritage photos (STATIC, Wikimedia Commons, with attribution). Empty = none related."""
    response.headers["Cache-Control"] = "public, max-age=86400"  # D-041: static seed data
    return await heritage_service.backdrops(
        db,
        destination_id,
        origin_id=origin_id,
        via_ids=[v[:80] for v in via or []],
        variant=variant,
        seen=[s[:300] for s in seen or []],
        seen_sites=[s[:80] for s in seen_sites or []],
        limit=limit,
    )
