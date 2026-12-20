"""Search orchestration and budgets (§4.5). No SQL, LLM or HTTP: reference data comes in as RefData,
inventory only through the provider registry.

Flow: templates → unique (mode, from, to, date) lookups (later legs also D+1) → concurrent lookups
(max 6 in flight, ≤ 40 lookups, ≤ 20 s) → beam join per template → metrics → ranking.
Simulated options join only in Demo Mode; a simulated option arriving in Live Mode is dropped and counted.
"""

from __future__ import annotations

import asyncio
import time as _time
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app.domain.enums import Mode, Provenance, SortProfile, Strictness
from app.domain.models import Itinerary, LegOption, LegQuery, LocationRef, TripRequirements
from app.domain.provenance import weakest
from app.route_engine import ranking, scoring, templates
from app.route_engine.combine import JoinContext, beam_join
from app.route_engine.geo import haversine_km, intra_city_transfer_min
from app.route_engine.hubs import CityNode

MAX_IN_FLIGHT = 6
MAX_LOOKUPS = 40
TIME_BUDGET_S = 20.0
SEGMENT_CAP = 15


@dataclass(frozen=True)
class Point:
    id: str
    kind: str  # airport | rail_station | bus_point | city
    code: str | None
    city_id: str | None
    lat: float | None
    lon: float | None


@dataclass
class RefData:
    """Everything the engine needs from reference tables, loaded by the service beforehand."""

    cities: dict[str, CityNode]
    points: dict[str, list[Point]]  # city id → member points (airports, stations, bus points)
    transfer_times: dict[tuple[str, str], tuple[int, Provenance]] = field(default_factory=dict)
    coords: dict[str, tuple[float, float]] = field(default_factory=dict)  # any loc id → (lat, lon)

    def __post_init__(self):
        for c in self.cities.values():
            self.coords.setdefault(c.id, (c.lat, c.lon))
        for pts in self.points.values():
            for p in pts:
                if p.lat is not None and p.lon is not None:
                    self.coords.setdefault(p.id, (p.lat, p.lon))

    @classmethod
    def from_rows(cls, rows: list[dict], transfer_rows: list[dict] | None = None) -> RefData:
        """Build from location rows (dicts with id, kind, name, code, city_id, lat, lon, hub_rank, has_*)."""
        cities = {
            r["id"]: CityNode(
                r["id"],
                r["name"],
                r["lat"],
                r["lon"],
                r.get("hub_rank"),
                r["has_airport"],
                r["has_major_station"],
            )
            for r in rows
            if r["kind"] == "city" and r.get("lat") is not None
        }
        points: dict[str, list[Point]] = {}
        for r in rows:
            if r["kind"] != "city" and r.get("city_id") in cities:
                points.setdefault(r["city_id"], []).append(
                    Point(r["id"], r["kind"], r.get("code"), r["city_id"], r.get("lat"), r.get("lon"))
                )
        tt = {
            (t["from_location_id"], t["to_location_id"]): (int(t["minutes"]), Provenance(t["provenance"]))
            for t in transfer_rows or []
        }
        return cls(cities=cities, points=points, transfer_times=tt)

    def transfer(self, a: str, b: str) -> tuple[int, Provenance]:
        if a == b:
            return 0, Provenance.STATIC
        if (a, b) in self.transfer_times:
            return self.transfer_times[(a, b)]
        if (b, a) in self.transfer_times:
            return self.transfer_times[(b, a)]
        if a in self.coords and b in self.coords:
            return intra_city_transfer_min(
                haversine_km(*self.coords[a], *self.coords[b])
            ), Provenance.ESTIMATED
        return 60, Provenance.ESTIMATED  # unknown coordinates: conservative default, labelled ESTIMATED

    def city_of(self, loc: str) -> str | None:
        if loc in self.cities:
            return loc
        for cid, pts in self.points.items():
            if any(p.id == loc for p in pts):
                return cid
        return None

    def egress(self, loc: str) -> int:
        """Minutes from the last point to its city centre (transfer_times, else the §4.2 estimate)."""
        city = self.city_of(loc)
        if city is None or city == loc:
            return 0
        return self.transfer(loc, city)[0]

    def leg_query(self, mode: Mode, a: str, b: str, d: date, is_demo: bool, pax: int) -> LegQuery:
        kinds = {Mode.FLIGHT: "airport", Mode.TRAIN: "rail_station", Mode.BUS: "bus_point"}[mode]

        def ref(cid: str) -> tuple[LocationRef, tuple[str, ...], tuple[str, ...]]:
            c = self.cities[cid]
            pts = [p for p in self.points.get(cid, []) if p.kind == kinds]
            loc = LocationRef(
                id=c.id,
                kind="city",
                name=c.name,
                lat=c.lat,
                lon=c.lon,
                has_airport=c.has_airport,
                has_major_station=c.has_major_station,
            )
            return loc, tuple(p.id for p in pts), tuple(p.code for p in pts if p.code)

        (o, op, oc), (dd, dp, dc) = ref(a), ref(b)
        return LegQuery(
            mode=mode,
            origin=o,
            destination=dd,
            date=d,
            passengers=pax,
            is_demo=is_demo,
            origin_points=op,
            destination_points=dp,
            origin_codes=oc,
            destination_codes=dc,
        )


@dataclass
class SegmentResult:
    key: tuple[Mode, str, str, date]
    real: list[LegOption] = field(default_factory=list)
    simulated: list[LegOption] = field(default_factory=list)
    provenance: Provenance = Provenance.UNAVAILABLE
    notes: list[str] = field(default_factory=list)
    handoff_links: list[dict[str, str]] = field(default_factory=list)
    searched: bool = True

    @property
    def status(self) -> str:
        if not self.searched:
            return "NOT_SEARCHED"
        return "OK" if (self.real or self.simulated) else "EMPTY"


@dataclass
class EngineResult:
    itineraries: list[Itinerary]
    segments: dict[tuple[Mode, str, str, date], SegmentResult]
    stats: Counter
    templates: list[str]
    # Every scored itinerary before ranking trims to the cards (Demo scenarios look here for their scripted
    # option when it did not make the cards, D-042). Not stored or shown by a normal search.
    candidates: list[Itinerary] = field(default_factory=list)


def segment_progress(r: SegmentResult) -> dict:
    mode, a, b, d = r.key
    state = {"OK": "done", "EMPTY": "empty", "NOT_SEARCHED": "not_searched"}[r.status]
    return {
        "segment": f"{a}>{b}@{d.isoformat()}",
        "mode": str(mode),
        "state": state,
        "provenance": str(r.provenance) if (r.real or r.simulated) else None,
        "count": len(r.real),
        "simulated_count": len(r.simulated),
        "notes": list(dict.fromkeys(r.notes)),
    }


ProgressFn = Callable[[dict], Awaitable[None] | None]


def allowed_modes(req: TripRequirements) -> set[Mode]:
    if req.strictness.modes == Strictness.HARD:
        return {Mode(m) for m in req.modes}
    return {Mode.FLIGHT, Mode.TRAIN, Mode.BUS}


def plan_lookups(tpls: list[templates.Template], d: date) -> list[tuple[Mode, str, str, date]]:
    """Unique lookups in template order (T0 first); later legs search D and D+1 (§4.5 step 1)."""
    seen: dict[tuple[Mode, str, str, date], None] = {}
    for t in tpls:
        for i, s in enumerate(t.segments):
            dates = (d,) if i == 0 else (d, d + timedelta(days=1))
            for m in s.modes:
                for x in dates:
                    seen[(m, s.from_city, s.to_city, x)] = None
    return list(seen)


async def _call(p, q: LegQuery):
    r = p.search(q)
    return await r if asyncio.iscoroutine(r) else r


async def _lookup(key, ref: RefData, registry, is_demo: bool, pax: int) -> SegmentResult:
    mode, a, b, d = key
    q = ref.leg_query(mode, a, b, d, is_demo, pax)
    sr = SegmentResult(key=key)
    labels: list[Provenance] = []
    for p in registry.for_search(mode, is_demo):
        try:
            r = await _call(p, q)
        except Exception as e:  # noqa: BLE001 — a failing provider never fails the search (§4.10)
            sr.notes.append(f"{getattr(p, 'id', '?')} unavailable ({type(e).__name__})")
            continue
        sr.real += r.real_options
        if r.simulated_options:
            if is_demo:
                sr.simulated += r.simulated_options
            else:  # defence in depth: never possible through the registry
                sr.notes.append("simulated options dropped in Live Mode")
        sr.handoff_links += [h for h in r.handoff_links if h not in sr.handoff_links]
        if r.note:
            sr.notes.append(r.note)
        if r.real_options or r.simulated_options:
            labels.append(r.provenance)
    if labels:
        sr.provenance = weakest(labels)
    return sr


async def run_lookups(
    keys: list[tuple[Mode, str, str, date]],
    ref: RefData,
    registry,
    is_demo: bool,
    pax: int,
    progress: ProgressFn | None = None,
    budget_s: float = TIME_BUDGET_S,
    max_lookups: int = MAX_LOOKUPS,
) -> dict[tuple, SegmentResult]:
    out: dict[tuple, SegmentResult] = {}
    for k in keys[max_lookups:]:
        out[k] = SegmentResult(key=k, searched=False, notes=["not searched: time budget"])
    todo = keys[:max_lookups]
    sem = asyncio.Semaphore(MAX_IN_FLIGHT)
    done_n = 0

    async def one(k):
        nonlocal done_n
        async with sem:
            res = await _lookup(k, ref, registry, is_demo, pax)
        out[k] = res
        done_n += 1
        if progress:
            r = progress(segment_progress(res) | {"done": done_n, "total": len(keys)})
            if asyncio.iscoroutine(r):
                await r

    tasks = [asyncio.create_task(one(k)) for k in todo]
    if tasks:
        _, pending = await asyncio.wait(tasks, timeout=budget_s)
        for t in pending:
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
    for k in todo:
        if k not in out:
            out[k] = SegmentResult(key=k, searched=False, notes=["not searched: time budget"])
    return out


def _segment_options(
    seg: templates.Segment, idx: int, d: date, results: dict[tuple, SegmentResult], is_demo: bool
) -> list[LegOption]:
    dates = (d,) if idx == 0 else (d, d + timedelta(days=1))
    opts: list[LegOption] = []
    for m in seg.modes:
        for x in dates:
            r = results.get((m, seg.from_city, seg.to_city, x))
            if r is None:
                continue
            opts += r.real
            if is_demo:
                opts += r.simulated
    return opts


async def search(
    req: TripRequirements,
    ref: RefData,
    registry,
    is_demo: bool,
    now: datetime,
    progress: ProgressFn | None = None,
    profile: SortProfile = SortProfile.BALANCED,
    budget_s: float = TIME_BUDGET_S,
) -> EngineResult:
    assert req.origin_id and req.destination_id and req.depart_date, "requirements incomplete"
    stats: Counter = Counter()
    origin, dest = ref.cities[req.origin_id], ref.cities[req.destination_id]
    pax = req.passengers.total if req.passengers else 1
    tpls = templates.build(origin, dest, list(ref.cities.values()), allowed_modes(req))
    keys = plan_lookups(tpls, req.depart_date)
    t0 = _time.monotonic()
    results = await run_lookups(keys, ref, registry, is_demo, pax, progress, budget_s)
    stats["lookups"] = sum(1 for r in results.values() if r.searched)
    stats["not_searched"] = sum(1 for r in results.values() if not r.searched)
    stats["search_ms"] = int((_time.monotonic() - t0) * 1000)
    ctx = JoinContext(
        req=req, depart_date=req.depart_date, transfer=ref.transfer, egress=ref.egress, earliest=now
    )
    its: list[Itinerary] = []
    for t in tpls:
        segs = [_segment_options(s, i, req.depart_date, results, is_demo) for i, s in enumerate(t.segments)]
        if any(not s for s in segs):
            continue
        its += beam_join(segs, ctx, t.name)
    for it in its:
        it.metrics = scoring.compute(it, pax, now, ref.egress)
    stats.update(ctx.stats)
    ranked = ranking.rank(its, req, profile)
    return EngineResult(
        itineraries=ranked, segments=results, stats=stats, templates=[t.name for t in tpls], candidates=its
    )
