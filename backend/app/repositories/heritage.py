"""heritage_sites queries (D-015). Selection logic lives in heritage_service."""

from __future__ import annotations

import math

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import HeritageSite

DEST_BOX_DEG = 2.0  # ≈ 220 km: covers the city and nearby tiers
PATH_BOX_DEG = 0.5  # ≈ 55 km boxes along the path: covers the 40 km corridor
PATH_STEP_KM = 90


def path_samples(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Points every ~90 km along the polyline (straight segments), endpoints included."""
    out: list[tuple[float, float]] = []
    for a, b in zip(points, points[1:], strict=False):
        km = math.hypot((b[0] - a[0]) * 111, (b[1] - a[1]) * 111 * math.cos(math.radians(a[0])))
        n = max(1, int(km // PATH_STEP_KM))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return [*out, points[-1]]


def _box(lat: float, lon: float, deg: float):
    return and_(
        HeritageSite.lat.between(lat - deg, lat + deg), HeritageSite.lon.between(lon - deg, lon + deg)
    )


async def candidates(
    db: AsyncSession, points: list[tuple[float, float]], dest_state: str | None
) -> list[HeritageSite]:
    """Sites with a photo near the destination (points[0]), along the path through all points, or in its state."""
    dest = points[0]
    conds = [_box(*dest, DEST_BOX_DEG)]
    if len(points) > 1:
        ordered = [points[1], *points[2:], dest]  # origin → via… → destination
        conds += [_box(lat, lon, PATH_BOX_DEG) for lat, lon in path_samples(ordered)]
    if dest_state:
        conds.append(HeritageSite.state == dest_state)
    stmt = (
        select(HeritageSite)
        .where(or_(*conds), func.jsonb_array_length(HeritageSite.images) > 0)
        .order_by(HeritageSite.prominence_rank)
        .limit(600)
    )
    return list((await db.execute(stmt)).scalars().all())
