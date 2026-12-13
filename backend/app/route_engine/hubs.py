"""Transfer-hub discovery (§4.3). Pure: works over a list of city LocationRefs with hub metadata."""

from __future__ import annotations

from dataclasses import dataclass

from app.route_engine.geo import haversine_km

K_DEFAULT = 4
K_WIDE = 7
ACCESS_RADIUS_KM = 300
DETOUR_MAX = 1.35


@dataclass(frozen=True)
class CityNode:
    id: str
    name: str
    lat: float
    lon: float
    hub_rank: int | None
    has_airport: bool
    has_major_station: bool


def dist(a: CityNode, b: CityNode) -> float:
    return haversine_km(a.lat, a.lon, b.lat, b.lon)


def hub_rank_bonus(rank: int | None) -> float:
    return 0.0 if rank is None else max(0.0, (5 - rank) / 4)


def access_hubs(near: CityNode, cities: list[CityNode], exclude: set[str]) -> list[CityNode]:
    out = [
        c
        for c in cities
        if c.id not in exclude
        and (c.has_airport or c.has_major_station)
        and dist(near, c) <= ACCESS_RADIUS_KM
    ]
    return sorted(out, key=lambda c: dist(near, c))


def select(origin: CityNode, dest: CityNode, cities: list[CityNode], k: int = K_DEFAULT) -> list[CityNode]:
    d_od = max(dist(origin, dest), 1.0)
    exclude = {origin.id, dest.id}
    access = {c.id for c in access_hubs(origin, cities, exclude)} | {
        c.id for c in access_hubs(dest, cities, exclude)
    }
    pool = [c for c in cities if c.id not in exclude and (c.hub_rank is not None or c.id in access)]
    scored = []
    for h in pool:
        ratio = (dist(origin, h) + dist(h, dest)) / d_od
        if ratio <= DETOUR_MAX or h.id in access:
            scored.append((ratio - 0.1 * hub_rank_bonus(h.hub_rank), h.id, h))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [h for _, _, h in scored[:k]]
