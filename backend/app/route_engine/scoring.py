"""Metrics, normalization, weight profiles, comfort table, confidence (§4.9)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from app.domain.enums import Mode, RiskLevel, SortProfile
from app.domain.models import BusAttributes, Itinerary, LegOption, Metrics, TrainAttributes
from app.domain.money import PriceRange, sum_ranges
from app.domain.provenance import itinerary_confidence

# (cost, duration, transfers, risk, comfort, confidence)
WEIGHTS: dict[SortProfile, tuple[float, float, float, float, float, float]] = {
    SortProfile.BALANCED: (0.30, 0.30, 0.10, 0.15, 0.10, 0.05),
    SortProfile.CHEAPEST: (0.60, 0.15, 0.05, 0.10, 0.05, 0.05),
    SortProfile.FASTEST: (0.15, 0.60, 0.10, 0.10, 0.0, 0.05),
    SortProfile.COMFORT: (0.20, 0.20, 0.15, 0.10, 0.30, 0.05),
}

TRAIN_CLASS_COMFORT = {
    "1A": 0.95,
    "EC": 0.9,
    "2A": 0.85,
    "FC": 0.8,
    "3A": 0.75,
    "3E": 0.72,
    "CC": 0.7,
    "SL": 0.5,
    "2S": 0.3,
}
RISK_VALUE = {RiskLevel.SAFE: 0.0, RiskLevel.TIGHT: 0.5, RiskLevel.RISKY: 1.0}


def leg_comfort(leg: LegOption) -> float:
    if leg.mode == Mode.FLIGHT:
        return 0.8
    if leg.mode == Mode.TRAIN:
        classes = leg.attributes.classes_available if isinstance(leg.attributes, TrainAttributes) else []
        return max((TRAIN_CLASS_COMFORT.get(c, 0.5) for c in classes), default=0.5)
    if leg.mode == Mode.BUS:
        a = leg.attributes
        if isinstance(a, BusAttributes) and a.ac.value is not None:
            sleeper = bool(a.seat_types.value and "sleeper" in a.seat_types.value)
            base = (0.65 if sleeper else 0.5) if a.ac.value else (0.45 if sleeper else 0.35)
            if leg.overnight and not sleeper:
                base -= 0.15
            return max(base, 0.1)
        return 0.4  # road estimate: unknown coach
    return 0.6


def compute(it: Itinerary, pax: int, now: datetime, egress: Callable[[str], int]) -> Metrics:
    priced = [leg.price for leg in it.legs if leg.price is not None]
    cost = sum_ranges([p.total(pax) for p in priced]) if priced else PriceRange.exact(0)
    dep, arr = it.depart_at, it.arrive_at
    duration = int((arr - dep).total_seconds() // 60) if dep and arr else sum(x.duration_min for x in it.legs)
    waiting = sum(max(t.gap_min, 0) for t in it.transfers)
    total_leg = sum(x.duration_min for x in it.legs) or 1
    comfort = sum(leg_comfort(x) * x.duration_min for x in it.legs) / total_leg - 0.05 * len(it.transfers)
    worst = max((t.risk for t in it.transfers), key=lambda r: RISK_VALUE[r], default=RiskLevel.SAFE)
    eg = egress(it.legs[-1].to_loc) if it.legs else 0
    return Metrics(
        cost=cost,
        cost_mid=cost.mid,
        duration_min=duration,
        waiting_min=waiting,
        transfers=len(it.legs) - 1,
        comfort=max(0.0, min(1.0, comfort)),
        risk=RISK_VALUE[worst],
        risk_level=worst,
        confidence=itinerary_confidence(list(it.legs), now),
        arrive_city_centre_at=(arr + timedelta(minutes=eg)) if arr else None,
        egress_min=eg,
    )


def _norm(vals: list[float]) -> list[float]:
    lo, hi = min(vals), max(vals)
    return [0.0 if hi == lo else (v - lo) / (hi - lo) for v in vals]


def score_all(its: list[Itinerary], profile: SortProfile) -> None:
    """Min-max normalize each metric within the result set, then weighted sum (lower is better)."""
    if not its:
        return
    w = WEIGHTS[profile]
    ms = [it.metrics for it in its]
    cols = [
        _norm([m.cost_mid for m in ms]),
        _norm([m.duration_min for m in ms]),
        _norm([m.transfers for m in ms]),
        _norm([m.risk for m in ms]),
        _norm([1 - m.comfort for m in ms]),
        _norm([1 - m.confidence for m in ms]),
    ]
    for i, it in enumerate(its):
        it.score = round(sum(w[k] * cols[k][i] for k in range(6)), 6)
