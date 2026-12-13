"""check(itinerary, requirements) → violations, split into hard vs preference (§4.6)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.enums import Mode, Strictness
from app.domain.models import Itinerary, TripRequirements

PREFERENCE_BUDGET_FACTOR = 1.15
MAX_WAIT_MIN = 12 * 60


@dataclass(frozen=True)
class Violation:
    code: str  # BUFFER, BUDGET, DEADLINE, MODE, WAIT, DEPART_WINDOW
    hard: bool
    message: str
    params: dict


def _cost_lb(it: Itinerary, pax: int) -> int:
    return sum((leg.price.min_minor if leg.price else 0) for leg in it.legs) * pax


def check(
    it: Itinerary, req: TripRequirements, arrive_city_centre_at: datetime | None = None
) -> list[Violation]:
    out: list[Violation] = []
    pax = req.passengers.total if req.passengers else 1
    for i, t in enumerate(it.transfers):
        if t.margin_min < 0:
            out.append(
                Violation(
                    "BUFFER",
                    True,
                    f"buffer {t.gap_min} min < {t.required_buffer_min} min required",
                    {"transfer": i, "gap": t.gap_min, "required": t.required_buffer_min},
                )
            )
        if t.gap_min > MAX_WAIT_MIN and not req.allow_overnight_layover:
            out.append(
                Violation(
                    "WAIT",
                    True,
                    f"wait of {t.gap_min // 60} h at {t.hub} exceeds 12 h",
                    {"transfer": i, "gap": t.gap_min},
                )
            )
    if req.budget_max_minor:
        lb = _cost_lb(it, pax)
        if req.strictness.budget == Strictness.HARD and lb > req.budget_max_minor:
            out.append(Violation("BUDGET", True, "over hard budget", {"by_minor": lb - req.budget_max_minor}))
        elif req.strictness.budget == Strictness.PREFERENCE:
            if lb > req.budget_max_minor * PREFERENCE_BUDGET_FACTOR:
                out.append(
                    Violation(
                        "BUDGET",
                        True,
                        "over budget by more than 15%",
                        {"by_minor": lb - req.budget_max_minor},
                    )
                )
            elif lb > req.budget_max_minor:
                out.append(Violation("BUDGET", False, "over budget", {"by_minor": lb - req.budget_max_minor}))
    if req.arrive_by:
        arr = arrive_city_centre_at if req.arrive_by_point == "city_centre" else it.arrive_at
        if arr is not None and arr > req.arrive_by:
            late = int((arr - req.arrive_by).total_seconds() // 60)
            out.append(
                Violation(
                    "DEADLINE",
                    req.strictness.arrive_by == Strictness.HARD,
                    f"late by {late} min",
                    {"late_min": late},
                )
            )
    allowed = set(req.modes)
    for leg in it.legs:
        if leg.mode in (Mode.HOTEL, Mode.CAB):
            continue
        if str(leg.mode) not in allowed:
            out.append(
                Violation(
                    "MODE",
                    req.strictness.modes == Strictness.HARD,
                    f"uses {leg.mode}",
                    {"mode": str(leg.mode)},
                )
            )
    return out


def hard_violations(v: list[Violation]) -> list[Violation]:
    return [x for x in v if x.hard]
