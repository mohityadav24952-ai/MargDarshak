"""Candidate templates T0/T1/T2 and mode eligibility (§4.4)."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.enums import Mode
from app.route_engine import hubs as hubs_mod
from app.route_engine.hubs import CityNode, dist

FLIGHT_MIN_KM = 150
BUS_MAX_KM = 900
MAX_T2_PAIRS = 3


@dataclass(frozen=True)
class Segment:
    from_city: str
    to_city: str
    modes: tuple[Mode, ...]


@dataclass(frozen=True)
class Template:
    name: str
    segments: tuple[Segment, ...]


def eligible_modes(a: CityNode, b: CityNode, allowed: set[Mode]) -> tuple[Mode, ...]:
    """Deterministic, from straight-line distance and available stations/airports. User modes only remove."""
    km = dist(a, b)
    out = []
    if Mode.FLIGHT in allowed and a.has_airport and b.has_airport and km >= FLIGHT_MIN_KM:
        out.append(Mode.FLIGHT)
    if Mode.TRAIN in allowed and a.has_major_station and b.has_major_station:
        out.append(Mode.TRAIN)  # actual service checked against train_stops at search time
    if Mode.BUS in allowed and km <= BUS_MAX_KM:
        out.append(Mode.BUS)
    return tuple(out)


def build(
    origin: CityNode, dest: CityNode, cities: list[CityNode], allowed: set[Mode], k: int = hubs_mod.K_DEFAULT
) -> list[Template]:
    out: list[Template] = []

    def seg(a: CityNode, b: CityNode) -> Segment | None:
        m = eligible_modes(a, b, allowed)
        return Segment(a.id, b.id, m) if m else None

    t0 = seg(origin, dest)
    if t0:
        out.append(Template("T0", (t0,)))
    hubs = hubs_mod.select(origin, dest, cities, k)
    for h in hubs:
        s1, s2 = seg(origin, h), seg(h, dest)
        if s1 and s2:
            out.append(Template(f"T1:{h.id}", (s1, s2)))
    exclude = {origin.id, dest.id}
    near_o = [
        c for c in hubs_mod.access_hubs(origin, cities, exclude) if dist(origin, c) < dist(origin, dest)
    ]
    near_d = hubs_mod.access_hubs(dest, cities, exclude)
    a2_pool = {c.id: c for c in [*hubs, *near_d]}
    pairs = []
    a2_order = list(a2_pool.values())
    for j, a2 in enumerate(a2_order):
        for i, a1 in enumerate(near_o):
            if a1.id == a2.id:
                continue
            total = dist(origin, a1) + dist(a1, a2) + dist(a2, dest)
            if total <= hubs_mod.DETOUR_MAX * max(dist(origin, dest), 1.0):
                pairs.append(((j, i), a1, a2))  # a2 preference first, then a1 nearest the origin
    pairs.sort(key=lambda p: p[0])
    for _, a1, a2 in pairs[:MAX_T2_PAIRS]:
        s = [seg(origin, a1), seg(a1, a2), seg(a2, dest)]
        if all(s):
            out.append(Template(f"T2:{a1.id}:{a2.id}", tuple(s)))  # type: ignore[arg-type]
    return out


def unique_segments(templates: list[Template]) -> list[tuple[Mode, str, str]]:
    seen: dict[tuple[Mode, str, str], None] = {}
    for t in templates:
        for s in t.segments:
            for m in s.modes:
                seen[(m, s.from_city, s.to_city)] = None
    return list(seen)
