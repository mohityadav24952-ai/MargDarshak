"""Dedup, Pareto front, labels, diversity, post-filters, reason codes (§4.9)."""

from __future__ import annotations

from datetime import timedelta

from app.domain.enums import Mode, Provenance, RiskLevel, SortProfile
from app.domain.models import Itinerary, TrainAttributes, TripRequirements
from app.route_engine.buffers import is_timetable_snapshot
from app.route_engine.scoring import score_all

MAX_CARDS = 6
VARIANT_WINDOW = timedelta(minutes=60)


def post_filter(its: list[Itinerary], req: TripRequirements) -> list[Itinerary]:
    if not its:
        return its
    fastest = min(it.metrics.duration_min for it in its)
    limit = 2 * fastest + 240
    out = [it for it in its if it.metrics.duration_min <= limit]
    if req.max_duration_min:
        out = [it for it in out if it.metrics.duration_min <= req.max_duration_min]
    return out


def _tie(it: Itinerary):
    return (it.score, it.depart_at.timestamp() if it.depart_at else 0, it.signature)


def dedup(its: list[Itinerary]) -> list[Itinerary]:
    best: dict[str, Itinerary] = {}
    for it in sorted(its, key=_tie):
        best.setdefault(it.signature, it)
    groups: list[Itinerary] = []
    for it in sorted(best.values(), key=_tie):
        for g in groups:
            if g.shape == it.shape and abs(g.depart_at - it.depart_at) <= VARIANT_WINDOW:
                g.variants.append(it)
                break
        else:
            groups.append(it)
    return groups


def pareto(its: list[Itinerary]) -> list[Itinerary]:
    def key(it):
        m = it.metrics
        return (m.cost_mid, m.duration_min, m.transfers, m.risk)

    front = []
    for a in its:
        ka = key(a)
        dominated = any(
            all(x <= y for x, y in zip(key(b), ka, strict=True)) and key(b) != ka for b in its if b is not a
        )
        if not dominated:
            front.append(a)
    return front


def _snapshot_train_into_flight(it: Itinerary) -> bool:
    return any(
        is_timetable_snapshot(a) and b.mode == Mode.FLIGHT for a, b in zip(it.legs, it.legs[1:], strict=False)
    )


def reasons_for(it: Itinerary, direct_best_min: int | None, req: TripRequirements) -> list[dict]:
    r: list[dict] = []
    m = it.metrics
    if it.label == "cheapest":
        r.append({"code": "CHEAPEST_OVERALL", "params": {}})
    if it.label == "fastest":
        r.append({"code": "FASTEST_OVERALL", "params": {}})
    if it.label == "comfort":
        r.append({"code": "MOST_COMFORTABLE", "params": {}})
    if direct_best_min and len(it.legs) > 1 and m.duration_min < direct_best_min:
        r.append({"code": "SAVES_X_MIN_VS_DIRECT", "params": {"minutes": direct_best_min - m.duration_min}})
    if it.transfers:
        mn = min(t.margin_min for t in it.transfers)
        if m.risk_level == RiskLevel.SAFE:
            r.append({"code": "SAFE_BUFFER_X_MIN", "params": {"minutes": mn}})
        else:
            r.append({"code": "TIGHT_CONNECTION_X_MIN", "params": {"minutes": mn}})
    if any(leg.price is not None and leg.provenance.price.label == Provenance.ESTIMATED for leg in it.legs):
        r.append({"code": "CONTAINS_ESTIMATED_FARE", "params": {}})
    if any(leg.price is None for leg in it.legs):
        r.append({"code": "CONTAINS_UNPRICED_LEG", "params": {}})
    if it.contains_simulated:
        r.append({"code": "CONTAINS_SIMULATED_LEG", "params": {}})
    if any(is_timetable_snapshot(leg) for leg in it.legs):
        years = {
            getattr(leg.attributes, "timetable_year", None) for leg in it.legs if is_timetable_snapshot(leg)
        }
        r.append(
            {"code": "TIMETABLE_SNAPSHOT", "params": {"year": max((y for y in years if y), default=None)}}
        )
    if any(
        isinstance(leg.attributes, TrainAttributes) and not leg.attributes.running_days_verified
        for leg in it.legs
    ):
        r.append({"code": "RUNNING_DAYS_NOT_VERIFIED", "params": {}})
    if req.budget_max_minor and m.cost.min_minor > req.budget_max_minor:
        r.append({"code": "OVER_BUDGET_BY_X", "params": {"minor": m.cost.min_minor - req.budget_max_minor}})
    if "LATE" in it.flags and req.arrive_by and m.arrive_city_centre_at:
        late = int((m.arrive_city_centre_at - req.arrive_by).total_seconds() // 60)
        r.append({"code": "LATE_BY_X", "params": {"minutes": max(late, 0)}})
    if "OVERNIGHT_LAYOVER" in it.flags:
        r.append({"code": "OVERNIGHT_LAYOVER_HOTEL_SUGGESTED", "params": {}})
    return r


def rank(
    its: list[Itinerary],
    req: TripRequirements,
    profile: SortProfile = SortProfile.BALANCED,
    limit: int = MAX_CARDS,
) -> list[Itinerary]:
    """Ranking never fails; ties broken by departure time."""
    if not its:
        return []
    its = post_filter(its, req)
    score_all(its, profile)
    its = dedup(its)
    score_all(its, profile)
    # preference violations rank lower
    for it in its:
        if "LATE" in it.flags or "OVER_BUDGET" in it.flags:
            it.score += 0.25
    ordered = sorted(its, key=_tie)
    chosen: list[Itinerary] = []

    def take(it: Itinerary, label: str) -> None:
        if it not in chosen:
            it.label = label
            chosen.append(it)

    rec_pool = [it for it in ordered if not _snapshot_train_into_flight(it)] or ordered
    take(rec_pool[0], "recommended")
    take(min(ordered, key=lambda it: (it.metrics.cost_mid, _tie(it))), "cheapest")
    take(min(ordered, key=lambda it: (it.metrics.duration_min, _tie(it))), "fastest")
    take(max(ordered, key=lambda it: (it.metrics.comfort, -it.score)), "comfort")
    front = pareto(ordered)
    for pool in (sorted(front, key=_tie), ordered):
        for it in pool:
            if len(chosen) >= limit:
                break
            if it in chosen:
                continue
            if all(it.shape != c.shape for c in chosen) or pool is ordered and len(chosen) < 3:
                take(it, "alternative")
    direct = [it.metrics.duration_min for it in ordered if len(it.legs) == 1]
    direct_best = min(direct) if direct else None
    final = sorted(chosen, key=lambda it: (0 if it.label == "recommended" else 1, _tie(it)))[:limit]
    for it in final:
        it.reasons = reasons_for(it, direct_best, req)
    return final
