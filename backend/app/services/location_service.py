"""Location autocomplete + entity resolution (§4.2, §2 step 5)."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import Location
from app.errors import NotFound
from app.repositories import locations as repo
from app.schemas.locations import LocationDetail, LocationSuggestion

KIND_ORDER = {"city": 0, "airport": 1, "rail_station": 2, "bus_point": 3}


@dataclass
class Candidate:
    id: str
    kind: str
    name: str
    alt_names: list[str]
    code: str | None
    city_id: str | None
    state: str | None
    popularity: int
    sim: float = 0.0


def _norm(s: str) -> str:
    return " ".join(s.lower().replace("-", " ").split())


def score(q: str, c: Candidate) -> float:
    """Deterministic ranking: exact code > name prefix > alt-name prefix > fuzzy; then kind and popularity."""
    qn = _norm(q)
    names = [_norm(c.name)] + [_norm(a) for a in c.alt_names]
    s = 0.0
    if c.code and qn == c.code.lower():
        s += 100
    if names[0].startswith(qn):
        s += 60
    elif any(n.startswith(qn) for n in names[1:]):
        s += 50
    elif any(any(w.startswith(qn) for w in n.split()) for n in names):
        s += 35
    fuzzy = max(SequenceMatcher(None, qn, n[: max(len(qn), 1) + 2]).ratio() for n in names)
    s += 30 * max(fuzzy, c.sim)
    s += {0: 12, 1: 6, 2: 4, 3: 0}[KIND_ORDER.get(c.kind, 3)]
    s += min(c.popularity, 100) / 10
    return s


def rank(q: str, cands: list[Candidate], limit: int) -> list[Candidate]:
    return sorted(cands, key=lambda c: (-score(q, c), c.name, c.id))[:limit]


def _cand(loc: Location, sim: float = 0.0) -> Candidate:
    return Candidate(
        loc.id,
        loc.kind,
        loc.name,
        list(loc.alt_names or []),
        loc.code,
        loc.city_id,
        loc.state,
        loc.popularity,
        sim,
    )


def to_suggestion(c: Candidate, city_names: dict[str, str]) -> LocationSuggestion:
    return LocationSuggestion(
        id=c.id,
        kind=c.kind,
        name=c.name,
        code=c.code,
        state=c.state,
        city_id=c.city_id,
        city_name=city_names.get(c.city_id or ""),
    )


async def search(db: AsyncSession, q: str, kinds: list[str] | None, limit: int) -> list[LocationSuggestion]:
    rows = await repo.candidates(db, q, kinds)
    ranked = rank(q, [_cand(loc, sim) for loc, sim in rows], limit)
    cities = await repo.get_many(db, list({c.city_id for c in ranked if c.city_id}))
    return [to_suggestion(c, {k: v.name for k, v in cities.items()}) for c in ranked]


@dataclass
class Resolution:
    location_id: str | None
    candidates: list[LocationSuggestion]
    did_you_mean: list[LocationSuggestion]


async def resolve(db: AsyncSession, name: str) -> Resolution:
    """Free-text place → one id, or ambiguous candidates (same-name places), or 'did you mean'."""
    hits = await search(db, name, ["city", "airport", "rail_station"], 8)
    qn = _norm(name)
    exact = [h for h in hits if _norm(h.name) == qn or (h.code and h.code.lower() == qn)]
    exact_cities = [h for h in exact if h.kind == "city"] or exact
    if len(exact_cities) == 1:
        return Resolution(exact_cities[0].id, [], [])
    if len(exact_cities) > 1:
        return Resolution(None, exact_cities, [])
    if hits and hits[0].kind == "city":
        top = rank(
            name, [Candidate(h.id, h.kind, h.name, [], h.code, h.city_id, h.state, 0) for h in hits], 2
        )
        if len(top) == 1 or score(name, top[0]) - score(name, top[1]) > 15:
            return Resolution(hits[0].id, [], [])
    return Resolution(None, [], hits[:3])


async def detail(db: AsyncSession, location_id: str) -> LocationDetail:
    loc = await repo.get(db, location_id)
    if loc is None:
        raise NotFound()
    members = await repo.members(db, loc.id) if loc.kind == "city" else []
    city = await repo.get(db, loc.city_id) if loc.city_id else None
    return LocationDetail(
        id=loc.id,
        kind=loc.kind,
        name=loc.name,
        code=loc.code,
        state=loc.state,
        city_id=loc.city_id,
        city_name=city.name if city else None,
        lat=loc.lat,
        lon=loc.lon,
        has_airport=loc.has_airport,
        has_major_station=loc.has_major_station,
        members=[
            LocationSuggestion(
                id=m.id,
                kind=m.kind,
                name=m.name,
                code=m.code,
                state=m.state,
                city_id=m.city_id,
                city_name=loc.name,
            )
            for m in members
        ],
    )
