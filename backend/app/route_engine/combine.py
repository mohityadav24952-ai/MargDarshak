"""Beam join, pruning and flexible-leg resolution (§4.6). Pure; no I/O.

Flexible-timing legs (road estimates) carry only a duration. They are scheduled backwards from the next
fixed leg, aiming for a SAFE margin when the earliest-departure bound allows it (D-009), forwards with a
SAFE margin after the required buffer when last (D-030), and two consecutive flexible legs merge into one road estimate.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.domain.enums import Mode, Provenance, RiskLevel, Strictness
from app.domain.models import Itinerary, LegOption, TransferInfo, TripRequirements
from app.domain.money import sum_ranges
from app.route_engine.buffers import SAFE_MARGIN, required_buffer, risk_for_margin
from app.route_engine.feasibility import MAX_WAIT_MIN, PREFERENCE_BUDGET_FACTOR
from app.route_engine.timetable import IST

BEAM = 20
OVERNIGHT_LAYOVER_MIN = 4 * 60
FLEX_DEFAULT_START = time(7, 0)

TransferFn = Callable[[str, str], tuple[int, Provenance]]


@dataclass
class JoinContext:
    req: TripRequirements
    depart_date: date
    transfer: TransferFn  # (from_loc, to_loc) -> (minutes, provenance); 0 when same point
    egress: Callable[[str], int]  # loc -> minutes to its city centre
    earliest: datetime | None = None  # e.g. now; nothing departs before this
    beam: int = BEAM
    stats: Counter = field(default_factory=Counter)

    @property
    def pax(self) -> int:
        return self.req.passengers.total if self.req.passengers else 1

    @property
    def window_from(self) -> datetime:
        dt = datetime.combine(self.depart_date, self.req.depart_window.from_, tzinfo=IST)
        return max(dt, self.earliest) if self.earliest else dt

    @property
    def window_to(self) -> datetime:
        return datetime.combine(self.depart_date, self.req.depart_window.to, tzinfo=IST)


@dataclass(frozen=True)
class Partial:
    legs: tuple[LegOption, ...] = ()
    pending: LegOption | None = None  # unscheduled flexible leg

    def cost_lb(self, pax: int) -> int:
        legs = [*self.legs, *([self.pending] if self.pending else [])]
        return sum((leg.price.min_minor if leg.price else 0) for leg in legs) * pax

    def est_arrival(self) -> datetime | None:
        if not self.legs:
            return None
        arr = self.legs[-1].arrive_at
        if self.pending and arr:
            arr = arr + timedelta(minutes=self.pending.duration_min)
        return arr


def _transfer_min(ctx: JoinContext, a: LegOption, b: LegOption) -> tuple[int, bool, Provenance]:
    if a.to_loc == b.from_loc:
        return 0, True, Provenance.STATIC
    m, prov = ctx.transfer(a.to_loc, b.from_loc)
    return m, False, prov


def merge_flexible(a: LegOption, b: LegOption) -> LegOption:
    price = sum_ranges([a.price, b.price]) if a.price and b.price else None
    return a.model_copy(
        update={
            "option_ref": LegOption.make_ref(a.offer_provider_id, f"{a.service_id}+{b.service_id}", None),
            "service_id": f"{a.service_id}+{b.service_id}",
            "to_loc": b.to_loc,
            "to_city": b.to_city,
            "duration_min": a.duration_min + b.duration_min,
            "price": price,
            "distance_km": (a.distance_km or 0) + (b.distance_km or 0) or None,
            "handoff_url": a.handoff_url,
        }
    )


def schedule(leg: LegOption, depart: datetime) -> LegOption:
    return leg.model_copy(
        update={"depart_at": depart, "arrive_at": depart + timedelta(minutes=leg.duration_min)}
    )


def _budget_ok(ctx: JoinContext, p: Partial) -> bool:
    b = ctx.req.budget_max_minor
    if not b:
        return True
    lb = p.cost_lb(ctx.pax)
    limit = b if ctx.req.strictness.budget == Strictness.HARD else b * PREFERENCE_BUDGET_FACTOR
    return lb <= limit


def _first_departure_ok(ctx: JoinContext, dep: datetime) -> bool:
    return ctx.window_from <= dep <= ctx.window_to


def extend(p: Partial, x: LegOption, ctx: JoinContext) -> Partial | None:
    if x.is_flexible:
        np = Partial(p.legs, merge_flexible(p.pending, x) if p.pending else x)
        if not _budget_ok(ctx, np):
            ctx.stats["budget"] += 1
            return None
        return np
    legs = list(p.legs)
    if p.pending is not None:
        flex = p.pending
        tr, same, _ = _transfer_min(ctx, flex, x)
        buf = required_buffer(flex, x, tr, same)
        latest_dep = x.depart_at - timedelta(minutes=buf + flex.duration_min)
        if legs:
            prev = legs[-1]
            tr0, same0, _ = _transfer_min(ctx, prev, flex)
            lower = prev.arrive_at + timedelta(minutes=required_buffer(prev, flex, tr0, same0))
        else:
            lower = ctx.window_from
        if latest_dep < lower:
            ctx.stats["buffer"] += 1
            return None
        dep = max(lower, latest_dep - timedelta(minutes=SAFE_MARGIN))
        if not legs and not _first_departure_ok(ctx, dep):
            ctx.stats["window"] += 1
            return None
        legs.append(schedule(flex, dep))
    elif legs:
        prev = legs[-1]
        tr, same, _ = _transfer_min(ctx, prev, x)
        gap = int((x.depart_at - prev.arrive_at).total_seconds() // 60)
        if gap < required_buffer(prev, x, tr, same):
            ctx.stats["buffer"] += 1
            return None
        if gap > MAX_WAIT_MIN and not ctx.req.allow_overnight_layover:
            ctx.stats["wait"] += 1
            return None
    else:
        if not _first_departure_ok(ctx, x.depart_at):
            ctx.stats["window"] += 1
            return None
    legs.append(x)
    np = Partial(tuple(legs), None)
    if not _budget_ok(ctx, np):
        ctx.stats["budget"] += 1
        return None
    if (
        ctx.req.arrive_by
        and ctx.req.strictness.arrive_by == Strictness.HARD
        and x.arrive_at > ctx.req.arrive_by
    ):
        ctx.stats["deadline"] += 1
        return None
    return np


def partial_score(p: Partial) -> float:
    """Arrival time (minutes) + cost (₹50 ≈ 1 minute). Lower is better."""
    arr = p.est_arrival()
    t = arr.timestamp() / 60 if arr else 0.0
    return t + p.cost_lb(1) / 100 / 50


def finalize(p: Partial, ctx: JoinContext, template: str) -> Itinerary | None:
    legs = list(p.legs)
    if p.pending is not None:
        flex = p.pending
        if legs:
            prev = legs[-1]
            tr, same, _ = _transfer_min(ctx, prev, flex)
            # A flexible road leg has no timetable: the traveller leaves when they choose. Plan it with a SAFE
            # margin after the required buffer (as the backwards case does, D-009); scheduling it at the bare
            # minimum made every such connection "0 min spare" and RISKY by construction.
            # A deadline still wins: the slack shrinks (never below the required buffer) to arrive in time.
            earliest = prev.arrive_at + timedelta(minutes=required_buffer(prev, flex, tr, same))
            dep = earliest + timedelta(minutes=SAFE_MARGIN)
            if ctx.req.arrive_by:
                egress = ctx.egress(flex.to_loc) if ctx.req.arrive_by_point == "city_centre" else 0
                latest = ctx.req.arrive_by - timedelta(minutes=flex.duration_min + egress)
                dep = max(earliest, min(dep, latest))
        else:
            start = max(ctx.window_from, datetime.combine(ctx.depart_date, FLEX_DEFAULT_START, tzinfo=IST))
            dep = start if start <= ctx.window_to else ctx.window_from
        legs.append(schedule(flex, dep))
    it = Itinerary(legs=tuple(legs), template=template)
    it.transfers = build_transfers(it.legs, ctx)
    for t in it.transfers:
        if t.overnight_layover:
            it.flags.add("OVERNIGHT_LAYOVER")
    if ctx.req.arrive_by:
        arr = it.arrive_at
        if ctx.req.arrive_by_point == "city_centre" and arr is not None:
            arr = arr + timedelta(minutes=ctx.egress(legs[-1].to_loc))
        if arr and arr > ctx.req.arrive_by:
            if ctx.req.strictness.arrive_by == Strictness.HARD:
                ctx.stats["deadline"] += 1
                return None
            it.flags.add("LATE")
    if ctx.req.budget_max_minor:
        lb = Partial(it.legs).cost_lb(ctx.pax)
        if lb > ctx.req.budget_max_minor:
            it.flags.add("OVER_BUDGET")
    return it


def _overnight_overlap(a: datetime, b: datetime) -> bool:
    """True if [a, b] overlaps 23:00–05:00 local."""
    cur = a.astimezone(IST)
    end = b.astimezone(IST)
    while cur < end:
        if cur.hour >= 23 or cur.hour < 5:
            return True
        cur += timedelta(minutes=30)
    return False


def build_transfers(legs: tuple[LegOption, ...], ctx: JoinContext) -> tuple[TransferInfo, ...]:
    out = []
    for a, b in zip(legs, legs[1:], strict=False):
        tr, same, prov = _transfer_min(ctx, a, b)
        req = required_buffer(a, b, tr, same)
        gap = int((b.depart_at - a.arrive_at).total_seconds() // 60)
        margin = gap - req
        risk = risk_for_margin(margin) or RiskLevel.RISKY
        if prov == Provenance.ESTIMATED and 0 <= margin < 30 and risk == RiskLevel.TIGHT and tr > 0:
            risk = RiskLevel.RISKY  # D-002: thin margin resting on an estimated transfer
        overnight = gap > OVERNIGHT_LAYOVER_MIN and _overnight_overlap(a.arrive_at, b.depart_at)
        out.append(
            TransferInfo(
                hub=a.to_city,
                transfer_min=tr,
                required_buffer_min=req,
                gap_min=gap,
                margin_min=margin,
                risk=risk,
                transfer_provenance=prov,
                overnight_layover=overnight,
            )
        )
    return tuple(out)


def beam_join(segments: list[list[LegOption]], ctx: JoinContext, template: str) -> list[Itinerary]:
    partials = [Partial()]
    for opts in segments:
        nxt: list[Partial] = []
        for p in partials:
            for x in opts:
                r = extend(p, x, ctx)
                if r is not None:
                    nxt.append(r)
        nxt.sort(key=partial_score)
        partials = nxt[: ctx.beam]
        if not partials:
            return []
    out = []
    for p in partials:
        it = finalize(p, ctx, template)
        if it is not None:
            out.append(it)
            ctx.stats["candidates"] += 1
    return out


def is_transport(leg: LegOption) -> bool:
    return leg.mode in (Mode.FLIGHT, Mode.TRAIN, Mode.BUS)
