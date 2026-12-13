"""Leg dependencies (§6.1): consecutive transport legs → 'connection' with the §4.7 buffer; the arrival leg →
hotel stay → 'check_in'. Also finds confirmed dependants put at risk by a failed/disrupted leg."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import LegOption
from app.route_engine.buffers import required_buffer


@dataclass(frozen=True)
class Dep:
    upstream_seq: int
    downstream_seq: int
    kind: str  # connection | check_in
    hub: str | None
    min_buffer_min: int


def build(transport: list[LegOption], transfer_min: list[int], hotel_seq: int | None) -> list[Dep]:
    """transport legs in seq order (1-based); transfer_min[i] = intra-city transfer between leg i and i+1."""
    out = []
    for i in range(len(transport) - 1):
        a, b = transport[i], transport[i + 1]
        tr = transfer_min[i] if i < len(transfer_min) else 0
        out.append(
            Dep(i + 1, i + 2, "connection", a.to_city, required_buffer(a, b, tr, a.to_loc == b.from_loc))
        )
    if hotel_seq is not None and transport:
        out.append(Dep(len(transport), hotel_seq, "check_in", transport[-1].to_city, 0))
    return out


def linked(leg_id: str, deps: list[tuple[str, str]]) -> set[str]:
    return {d for u, d in deps if u == leg_id} | {u for u, d in deps if d == leg_id}
