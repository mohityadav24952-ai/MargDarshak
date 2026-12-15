"""Location queries (pg_trgm candidate retrieval; ranking happens in location_service)."""

from __future__ import annotations

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.db_models import Location, TransferTime


async def candidates(
    db: AsyncSession, q: str, kinds: list[str] | None, limit: int = 60
) -> list[tuple[Location, float, str | None]]:
    """Candidates with similarity and their city's name (joined, so search is one round trip; D-025)."""
    qn = q.lower()
    sim = func.word_similarity(qn, Location.search_text)
    city = aliased(Location)
    stmt = (
        select(Location, sim.label("sim"), city.name)
        .outerjoin(city, city.id == Location.city_id)
        .where(or_(Location.search_text.like(f"%{qn}%"), sim > 0.3))
        .order_by(sim.desc(), Location.popularity.desc())
        .limit(limit)
    )
    if kinds:
        stmt = stmt.where(Location.kind.in_(kinds))
    return [(row[0], float(row[1] or 0), row[2]) for row in (await db.execute(stmt)).all()]


async def get(db: AsyncSession, location_id: str) -> Location | None:
    return await db.get(Location, location_id)


async def get_many(db: AsyncSession, ids: list[str]) -> dict[str, Location]:
    if not ids:
        return {}
    rows = (await db.execute(select(Location).where(Location.id.in_(ids)))).scalars().all()
    return {r.id: r for r in rows}


async def members(db: AsyncSession, city_id: str) -> list[Location]:
    return list(
        (
            await db.execute(
                select(Location)
                .where(Location.city_id == city_id)
                .order_by(Location.kind, Location.popularity.desc())
            )
        )
        .scalars()
        .all()
    )


async def all_cities(db: AsyncSession) -> list[Location]:
    return list((await db.execute(select(Location).where(Location.kind == "city"))).scalars().all())


async def transfer_minutes(db: AsyncSession, a: str, b: str) -> TransferTime | None:
    return await db.get(TransferTime, (a, b))


async def set_trgm_threshold(db: AsyncSession, value: float = 0.3) -> None:
    await db.execute(text(f"SET pg_trgm.word_similarity_threshold = {float(value)}"))
