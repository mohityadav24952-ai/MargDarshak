"""Last-mile cab suggestions (§4.11). Suggestion only: no cab API is integrated, nothing is bookable.
A suggestion is added for a transfer between two different points, or between the first/last point and its
city centre, when the straight-line distance is over 8 km. Duration and fare are ESTIMATED ranges (per-km
table in fares.py); the link is a Google Maps directions URL (public Maps URLs scheme, no API key)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode

from app.domain.enums import Provenance
from app.domain.models import LegOption
from app.domain.money import PriceRange
from app.route_engine.fares import cab_fare
from app.route_engine.geo import haversine_km, intra_city_transfer_min, road_km

MIN_KM = 8.0


@dataclass(frozen=True)
class CabSuggestion:
    where: str  # "start" | "transfer" | "end"
    after_leg_seq: int  # 0 = before the first leg
    from_loc: str
    to_loc: str
    road_km: float
    duration_min: int
    fare: PriceRange
    provenance: Provenance
    map_url: str


def directions_url(a: tuple[float, float], b: tuple[float, float]) -> str:
    q = {
        "api": "1",
        "origin": f"{a[0]:.5f},{a[1]:.5f}",
        "destination": f"{b[0]:.5f},{b[1]:.5f}",
        "travelmode": "driving",
    }
    return "https://www.google.com/maps/dir/?" + urlencode(q)


def _one(
    where: str, seq: int, a: str, b: str, coords: dict[str, tuple[float, float]]
) -> CabSuggestion | None:
    if a == b or a not in coords or b not in coords:
        return None
    km = haversine_km(*coords[a], *coords[b])
    if km <= MIN_KM:
        return None
    return CabSuggestion(
        where=where,
        after_leg_seq=seq,
        from_loc=a,
        to_loc=b,
        road_km=round(road_km(km), 1),
        duration_min=intra_city_transfer_min(km),
        fare=cab_fare(road_km(km)),
        provenance=Provenance.ESTIMATED,
        map_url=directions_url(coords[a], coords[b]),
    )


def suggest(legs: list[LegOption], coords: dict[str, tuple[float, float]]) -> list[CabSuggestion]:
    out: list[CabSuggestion] = []
    if not legs:
        return out
    first, last = legs[0], legs[-1]
    cands = [("start", 0, first.from_city, first.from_loc)]
    cands += [
        ("transfer", i + 1, a.to_loc, b.from_loc)
        for i, (a, b) in enumerate(zip(legs, legs[1:], strict=False))
    ]
    cands.append(("end", len(legs), last.to_loc, last.to_city))
    for where, seq, a, b in cands:
        s = _one(where, seq, a, b, coords)
        if s is not None:
            out.append(s)
    return out
