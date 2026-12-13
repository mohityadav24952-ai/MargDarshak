"""Anchored search for recovery (§4, P4): alternatives for one segment that depart after a time and arrive
before a deadline (each including the §4.7 buffers). No SQL/HTTP: lookups go through engine.run_lookups."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.domain.enums import Mode, RiskLevel
from app.domain.models import LegOption
from app.route_engine import engine
from app.route_engine.buffers import SAFE_MARGIN, required_buffer, risk_for_margin
from app.route_engine.combine import schedule


@dataclass
class Anchored:
    option: LegOption
    margin_min: int | None  # spare minutes before the next fixed leg (None = last leg)
    risk: RiskLevel


async def find_alternatives(
    ref: engine.RefData,
    registry,
    *,
    mode: Mode | None,
    from_city: str,
    to_city: str,
    dates: list[date],
    is_demo: bool,
    pax: int,
    depart_after: datetime,
    next_leg: LegOption | None,
    exclude_refs: set[str] = frozenset(),
    modes: tuple[Mode, ...] = (Mode.FLIGHT, Mode.TRAIN, Mode.BUS),
    limit: int = 5,
) -> list[Anchored]:
    """Options for from_city → to_city that leave after depart_after and still make next_leg (if any)."""
    use_modes = (mode,) if mode else modes
    keys = [(m, from_city, to_city, d) for m in use_modes for d in dates]
    res = await engine.run_lookups(keys, ref, registry, is_demo, pax)
    out: list[Anchored] = []
    for r in res.values():
        for o in [*r.real, *(r.simulated if is_demo else [])]:
            if o.option_ref in exclude_refs:
                continue
            if o.is_flexible:
                if next_leg is None or next_leg.depart_at is None:
                    o = schedule(o, depart_after)
                else:
                    tr, _ = ref.transfer(o.to_loc, next_leg.from_loc)
                    arrive = next_leg.depart_at - timedelta(minutes=required_buffer(o, next_leg, tr))
                    o = schedule(o, arrive - timedelta(minutes=o.duration_min))
            if o.depart_at < depart_after:
                continue
            margin = None
            risk = RiskLevel.SAFE
            if next_leg is not None and next_leg.depart_at is not None:
                tr, _ = ref.transfer(o.to_loc, next_leg.from_loc)
                need = required_buffer(o, next_leg, tr, o.to_loc == next_leg.from_loc)
                margin = int((next_leg.depart_at - o.arrive_at).total_seconds() // 60) - need
                r_level = risk_for_margin(margin)
                if r_level is None:
                    continue  # infeasible connection
                risk = r_level
            if o.offer_provider_id == "road_estimate":
                risk = RiskLevel.RISKY  # flexible road timing is never a safe recovery
            out.append(Anchored(o, margin, risk))
    order = {RiskLevel.SAFE: 0, RiskLevel.TIGHT: 1, RiskLevel.RISKY: 2}
    out.sort(
        key=lambda a: (
            order[a.risk],
            a.option.arrive_at,
            a.option.price.min_minor if a.option.price else 10**12,
        )
    )
    return out[:limit]


__all__ = ["find_alternatives", "Anchored", "SAFE_MARGIN"]
