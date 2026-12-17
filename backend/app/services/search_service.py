"""Search sessions, persisted search runs, options, alternatives and handoff links (§4.5, §9.2, §9.4).

start_search commits the search_runs row first, then runs the engine in an in-process task that writes
progress + heartbeat_at every 2 s. A run whose heartbeat is older than 60 s is reported as failed
("interrupted") on the next read; the user retries in one click. At most 3 concurrent searches → 429.
"""

from __future__ import annotations

import asyncio
import re
import time as _time
import uuid
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import AppSession, JourneyOption, SearchRun, SearchSession
from app.domain.enums import Mode, Provenance
from app.domain.models import (
    BusAttributes,
    FlightAttributes,
    Itinerary,
    LegOption,
    TrainAttributes,
    TripRequirements,
)
from app.domain.money import whole_rupees
from app.domain.provenance import summary
from app.errors import Conflict, NotFound, SearchBusy, ValidationFailed
from app.providers.base import QuotaExhausted
from app.providers.registry import get_registry
from app.repositories import search as repo
from app.route_engine import engine, facets
from app.route_engine.engine import RefData
from app.route_engine.timetable import IST
from app.schemas.common import Money, ProvenanceSetOut
from app.schemas.search import (
    AlternativeGroup,
    AlternativesOut,
    FareClassOut,
    HandoffLink,
    HandoffLinksOut,
    LegOut,
    OptionOut,
    RequirementsState,
    RunOut,
    SearchSessionOut,
    SearchStarted,
    SegmentProgress,
    TransferOut,
)
from app.services import requirements_service
from app.services.handoff_service import bus_route_links
from app.services.handoff_service import card as handoff_card

log = structlog.get_logger()

MAX_CONCURRENT = 3
HEARTBEAT_S = 2.0
STALE_AFTER = timedelta(seconds=60)
REF_TTL_S = 3600
SIM_GROUP_LABEL = {"BUS": "Demo inventory, not real buses"}
LIVE_BUS_FACETS_NOTE = (
    "Bus categories appear when real listings are available; book on the operator or aggregator site."
)

_tasks: set[asyncio.Task] = set()
_ref_cache: tuple[float, RefData] | None = None


# ---------------------------------------------------------------- reference data


async def get_ref(db: AsyncSession) -> RefData:
    global _ref_cache
    if _ref_cache and _time.monotonic() - _ref_cache[0] < REF_TTL_S:
        return _ref_cache[1]
    rows, tts = await repo.reference_rows(db)
    ref = RefData.from_rows(rows, tts)
    _ref_cache = (_time.monotonic(), ref)
    return ref


_PLACE_ID = re.compile(r"\bcity:[a-z0-9][a-z0-9_-]*")


def place_label(names: dict[str, str], place_id: str | None) -> str:
    """Display name for a reference id ("city:bengaluru" → "Bengaluru"); never shows the raw id."""
    if not place_id:
        return "?"
    if place_id in names:
        return names[place_id]
    raw = place_id.split(":", 1)[-1] if ":" in place_id else place_id
    return re.sub(r"[-_]+", " ", raw).title()


def humanize_place_ids(text: str, names: dict[str, str]) -> str:
    """Replace any raw reference id inside a stored text (older journey titles) with its display name."""
    return _PLACE_ID.sub(lambda m: place_label(names, m.group(0)), text or "")


async def city_names(db: AsyncSession) -> dict[str, str]:
    """City id → name from the cached reference data (no query while the cache is warm)."""
    return {cid: c.name for cid, c in (await get_ref(db)).cities.items()}


def set_ref(ref: RefData | None) -> None:
    global _ref_cache
    _ref_cache = (_time.monotonic(), ref) if ref else None


# ---------------------------------------------------------------- views


def _money(p) -> Money | None:
    return Money(min_minor=p.min_minor, max_minor=p.max_minor) if p is not None else None


def leg_summary(leg: LegOption) -> str:
    a = leg.attributes
    if isinstance(a, FlightAttributes):
        stops = "non-stop" if a.stops == 0 else f"{a.stops} stop{'s' if a.stops > 1 else ''}"
        return f"{a.airline} {'/'.join(a.flight_numbers)} · {stops}"
    if isinstance(a, TrainAttributes):
        return f"{leg.service_name} · {'/'.join(a.classes_available) or 'classes unknown'}"
    if isinstance(a, BusAttributes) and a.ac.value is not None:
        seat = " + ".join(s.replace("_", "-").capitalize() for s in (a.seat_types.value or []))
        layout = f" ({a.layout.value})" if a.layout.value else ""
        return f"{'AC' if a.ac.value else 'Non-AC'} {seat}{layout}".strip()
    if leg.is_flexible:
        return "Road journey (estimate, timing flexible)"
    return leg.service_name


def leg_out(leg: LegOption, seq: int) -> LegOut:
    return LegOut(
        seq=seq,
        option_ref=leg.option_ref,
        mode=str(leg.mode),
        offer_provider_id=leg.offer_provider_id,
        service_name=leg.service_name,
        summary=leg_summary(leg),
        from_loc=leg.from_loc,
        to_loc=leg.to_loc,
        from_city=leg.from_city,
        to_city=leg.to_city,
        depart_at=leg.depart_at,
        arrive_at=leg.arrive_at,
        duration_min=leg.duration_min,
        flexible_timing=leg.depart_at is None or leg.offer_provider_id == "road_estimate",
        price=_money(leg.price),
        classes=[
            FareClassOut(code=c.code, price=_money(c.price), provenance=str(c.provenance))
            for c in leg.classes
        ],
        attributes=leg.attributes.model_dump(mode="json") if leg.attributes else None,
        provenance=ProvenanceSetOut.model_validate(leg.provenance.model_dump(mode="json")),
        booking_mode=str(leg.booking_mode),
        handoff_url=leg.handoff_url,
        is_simulated=leg.is_simulated,
        overnight=leg.overnight,
        distance_km=leg.distance_km,
    )


def serialize_legs(it: Itinerary) -> list[dict[str, Any]]:
    out = []
    for i, leg in enumerate(it.legs):
        t = it.transfers[i] if i < len(it.transfers) else None
        out.append(
            {
                "seq": i + 1,
                "leg": leg.model_dump(mode="json"),
                "transfer_after": {k: str(v) if hasattr(v, "value") else v for k, v in asdict(t).items()}
                if t
                else None,
                "egress_min": it.metrics.egress_min if (it.metrics and i == len(it.legs) - 1) else None,
            }
        )
    return out


def load_legs(raw: list[dict]) -> list[LegOption]:
    return [LegOption.model_validate(x["leg"]) for x in sorted(raw, key=lambda x: x["seq"])]


def option_out(row: JourneyOption, is_demo: bool) -> OptionOut:
    raw = sorted(row.legs, key=lambda x: x["seq"])
    legs = [LegOption.model_validate(x["leg"]) for x in raw]
    egress = raw[-1].get("egress_min") if raw else None
    arr = row.arrive_at
    return OptionOut(
        id=row.id,
        search_run_id=row.search_run_id,
        is_demo=is_demo,
        rank=row.rank,
        label=row.label,
        cost=Money(min_minor=row.cost_min_minor, max_minor=row.cost_max_minor),
        duration_min=row.duration_min,
        transfers=row.transfers,
        risk_level=row.risk_level,
        depart_at=row.depart_at,
        arrive_at=arr,
        arrive_city_centre_at=(arr + timedelta(minutes=egress)) if (arr and egress is not None) else None,
        legs=[leg_out(leg, i + 1) for i, leg in enumerate(legs)],
        connections=[TransferOut(**x["transfer_after"]) for x in raw if x.get("transfer_after")],
        provenance_summary=row.provenance_summary,
        contains_simulated=row.contains_simulated,
        reasons=row.reasons or [],
        derived_from_option_id=row.derived_from_option_id,
    )


def option_row(run_id: uuid.UUID, it: Itinerary, rank: int) -> JourneyOption:
    m = it.metrics
    label, contains_sim = summary(list(it.legs))
    return JourneyOption(
        id=uuid.uuid4(),
        search_run_id=run_id,
        rank=rank,
        label=it.label,
        signature=it.signature,
        score=round(it.score, 4),
        cost_min_minor=m.cost.min_minor,
        cost_max_minor=m.cost.max_minor,
        duration_min=m.duration_min,
        transfers=m.transfers,
        depart_at=it.depart_at,
        arrive_at=it.arrive_at,
        risk_level=str(m.risk_level),
        provenance_summary=str(label),
        contains_simulated=contains_sim,
        legs=serialize_legs(it),
        reasons=it.reasons,
    )


def explanation(its: list[Itinerary]) -> str | None:
    """Deterministic one-liner; the LLM wording (P5) replaces it when available."""
    if not its:
        return None
    best = its[0]
    chain = " → ".join(f"{leg.mode.title()} to {leg.to_city.split(':')[-1].title()}" for leg in best.legs)
    return (
        f"Recommended: {chain}. Ranked {len(its)} options by cost, time, connection risk and data confidence."
    )


# ---------------------------------------------------------------- search sessions


async def _state(db: AsyncSession, ss: SearchSession) -> RequirementsState:
    req = TripRequirements.model_validate(ss.requirements or {})
    known = await repo.known_location_ids(db, [req.origin_id, req.destination_id])
    v = requirements_service.validate(req, known_ids=known)
    return RequirementsState(
        requirements=req,
        requirements_version=ss.requirements_version,
        missing_fields=v.missing_fields,
        conflicts=v.conflicts,
        status=v.status,
    )


async def create_search_session(
    db: AsyncSession,
    sess: AppSession,
    *,
    trip_direction: str = "outbound",
    outbound_journey_id: uuid.UUID | None = None,
    requirements: TripRequirements | None = None,
) -> SearchSession:
    now = clock.now()
    ss = SearchSession(
        id=uuid.uuid4(),
        session_id=sess.id,
        is_demo=sess.demo_mode,  # copied at creation, never updated (§11.1)
        trip_direction=trip_direction,
        outbound_journey_id=outbound_journey_id,
        status="collecting",
        requirements=(requirements or TripRequirements()).model_dump(mode="json", by_alias=True),
        requirements_version=1 if requirements else 0,
        created_at=now,
        updated_at=now,
    )
    db.add(ss)
    await db.flush()
    return ss


async def session_out(db: AsyncSession, ss: SearchSession) -> SearchSessionOut:
    run = await repo.latest_run(db, ss.id)
    msgs = await repo.messages(db, ss.id)
    return SearchSessionOut(
        id=ss.id,
        is_demo=ss.is_demo,
        trip_direction=ss.trip_direction,
        outbound_journey_id=ss.outbound_journey_id,
        status=ss.status,
        state=await _state(db, ss),
        latest_run_id=run.id if run else None,
        messages=[
            {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at} for m in msgs
        ],
    )


async def owned(db: AsyncSession, sess: AppSession, ss_id: uuid.UUID) -> SearchSession:
    ss = await repo.get_search_session(db, ss_id, sess.id)
    if ss is None:
        raise NotFound("Search session not found.")
    return ss


async def put_requirements(db: AsyncSession, ss: SearchSession, req: TripRequirements) -> RequirementsState:
    ss.requirements = req.model_dump(mode="json", by_alias=True)
    ss.requirements_version += 1
    ss.updated_at = clock.now()
    state = await _state(db, ss)
    ss.status = "ready" if state.status == "ready" else "collecting"
    await db.flush()
    return state


# ---------------------------------------------------------------- runs


async def start_search(db: AsyncSession, ss: SearchSession, registry=None) -> SearchStarted:
    state = await _state(db, ss)
    if state.status != "ready":
        raise ValidationFailed(
            "Requirements are incomplete or conflicting.",
            details={"missing_fields": state.missing_fields, "conflicts": state.conflicts},
        )
    now = clock.now()
    if await repo.count_running(db, now - STALE_AFTER) >= MAX_CONCURRENT:
        raise SearchBusy(headers={"Retry-After": "5"})
    run = SearchRun(
        id=uuid.uuid4(),
        search_session_id=ss.id,
        requirements_version=ss.requirements_version,
        requirements_snapshot=state.requirements.model_dump(mode="json", by_alias=True),
        status="running",
        progress=[],
        stats={},
        heartbeat_at=now,
        started_at=now,
    )
    db.add(run)
    ss.status = "searching"
    await db.commit()  # persist before executing (rule 6)
    spawn(run_search(run.id, state.requirements, ss.is_demo, registry))
    return SearchStarted(run_id=run.id, status="running")


def spawn(coro) -> asyncio.Task:
    t = asyncio.create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return t


async def run_search(run_id: uuid.UUID, req: TripRequirements, is_demo: bool, registry=None) -> None:
    from sqlalchemy import update

    from app.db import session_scope

    registry = registry or get_registry()
    progress: list[dict] = []
    stop = asyncio.Event()

    async def heartbeat():
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=HEARTBEAT_S)
            except TimeoutError:
                pass
            if stop.is_set():
                return
            async with session_scope() as db:
                await db.execute(
                    update(SearchRun)
                    .where(SearchRun.id == run_id, SearchRun.status == "running")
                    .values(heartbeat_at=clock.now(), progress=list(progress))
                )

    hb = asyncio.create_task(heartbeat())
    try:
        async with session_scope() as db:
            ref = await get_ref(db)
        req = to_city_requirements(req, ref)
        t0 = _time.perf_counter()
        res = await engine.search(req, ref, registry, is_demo, clock.now(), progress=progress.append)
        search_ms = round((_time.perf_counter() - t0) * 1000)
        rows = [option_row(run_id, it, i + 1) for i, it in enumerate(res.itineraries)]
        final_progress = [engine.segment_progress(r) for r in res.segments.values()]
        # D-029: finish with the template explanation at once; the optional LLM wording follows in the
        # background and only replaces the text (it never changes options). Lost on restart = template stays.
        enrich = bool(res.itineraries) and llm_explain_available()
        stats = {k: v for k, v in res.stats.items()} | {
            "templates": res.templates,
            "explanation": explanation(res.itineraries),
            "explanation_pending": enrich,
            "timing_ms": {"search": search_ms},
        }
        stop.set()
        await hb
        t1 = _time.perf_counter()
        async with session_scope() as db:
            for r in rows:
                db.add(r)
            await db.execute(
                update(SearchRun)
                .where(SearchRun.id == run_id)
                .values(
                    status="completed",
                    progress=final_progress,
                    stats=stats,
                    finished_at=clock.now(),
                    heartbeat_at=clock.now(),
                )
            )
            await db.execute(
                update(SearchSession)
                .where(SearchSession.id == SearchRun.search_session_id, SearchRun.id == run_id)
                .values(status="results")
            )
        persist_ms = round((_time.perf_counter() - t1) * 1000)
        log.info(
            "search_run_done",
            run_id=str(run_id),
            search_ms=search_ms,
            persist_ms=persist_ms,
            options=len(rows),
            segments=len(res.segments),
        )
        if enrich:
            spawn(enrich_explanation(run_id, res.itineraries, stats))
    except Exception as e:  # noqa: BLE001 — the run is marked failed; the user retries in one click
        stop.set()
        log.exception("search_run_failed", run_id=str(run_id))
        try:
            async with session_scope() as db:
                await db.execute(
                    update(SearchRun)
                    .where(SearchRun.id == run_id)
                    .values(
                        status="failed",
                        error=str(e)
                        if isinstance(e, PlaceNotSearchable)
                        else f"search failed ({type(e).__name__})",
                        finished_at=clock.now(),
                    )
                )
        except Exception:  # noqa: BLE001
            log.exception("search_run_fail_mark_failed", run_id=str(run_id))
    finally:
        stop.set()
        if not hb.done():
            hb.cancel()


def llm_explain_available() -> bool:
    from app.agents.llm.router import get_router

    return get_router().available()


async def enrich_explanation(run_id: uuid.UUID, its: list[Itinerary], stats: dict) -> None:
    """Replace the stored template explanation with the LLM wording (system facts only, rule 8)."""
    from sqlalchemy import update

    from app.db import session_scope

    t0 = _time.perf_counter()
    text = None
    try:
        text = await explain_llm(its, stats.get("explanation") or "")
    except Exception:  # noqa: BLE001 — optional; the template stays
        log.exception("explain_enrich_failed", run_id=str(run_id))
    llm_ms = round((_time.perf_counter() - t0) * 1000)
    new = stats | {
        "explanation_pending": False,
        "timing_ms": (stats.get("timing_ms") or {}) | {"explain": llm_ms},
    }
    if text:
        new["explanation"] = text
    try:
        async with session_scope() as db:
            await db.execute(update(SearchRun).where(SearchRun.id == run_id).values(stats=new))
    except Exception:  # noqa: BLE001
        log.exception("explain_enrich_store_failed", run_id=str(run_id))
    log.info("search_explain_done", run_id=str(run_id), explain_ms=llm_ms, used_llm=bool(text))


async def explain_llm(its: list[Itinerary], fallback: str) -> str:
    """Planner explain_results node: LLM over system facts only (labels, metrics, reason codes); template else."""
    from app.agents.llm.router import AllProvidersFailed, get_router
    from app.agents.planner_graph import prompt

    router = get_router()
    if not its or not router.available():
        return fallback
    facts = [
        {
            "rank": rank,
            "label": it.label,
            "duration": _duration_text(it.metrics.duration_min),
            "transfers": it.metrics.transfers,
            # the exact text the route card shows (same half-up rounding), so the summary cannot disagree
            "price": _price_text(it.metrics.cost.min_minor, it.metrics.cost.max_minor),
            "connection_risk": str(it.metrics.risk_level).lower(),
            "modes": [str(x.mode).lower() for x in it.legs],
            "simulated": it.contains_simulated,
            "reasons": [r.get("code") for r in it.reasons][:4],
        }
        for rank, it in enumerate(its[:4], start=1)
        if it.metrics is not None
    ]
    import json as _json

    try:
        res = await router.complete(
            "explain_results",
            [
                {
                    "role": "system",
                    "content": prompt("explain_results", facts=_json.dumps(facts, default=str)),
                },
                {"role": "user", "content": "Explain the top routes."},
            ],
        )
    except AllProvidersFailed:
        return fallback
    text = plain_text(res.text)
    return text[:700] if text else fallback


def _duration_text(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{h} h {m} min" if h and m else f"{h} h" if h else f"{m} min"


def _price_text(min_minor: int, max_minor: int) -> str:
    lo, hi = whole_rupees(min_minor), whole_rupees(max_minor)
    return f"₹{lo:,}" if lo == hi else f"₹{lo:,}–₹{hi:,}"


_MD_LIST = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.MULTILINE)
_MD_EMPH = re.compile(r"(\*\*|__|`)")


def plain_text(text: str | None) -> str:
    """The summary is shown as plain text: drop Markdown list markers, numbering and emphasis, and join lines,
    so a model's own "1. … 3." numbering or **bold** never reaches the page (D-030)."""
    t = _MD_EMPH.sub("", text or "")
    t = _MD_LIST.sub("", t)
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    out = ""
    for ln in lines:
        out = f"{out} {ln}" if out and out[-1] in ".!?:;" else f"{out}. {ln}" if out else ln
    return out.strip()


class PlaceNotSearchable(ValueError):
    pass


def to_city_requirements(req: TripRequirements, ref: RefData) -> TripRequirements:
    """A picked station/airport/bus point searches from its city (§4.2); a place with no city cannot."""
    o, d = ref.city_of(req.origin_id or ""), ref.city_of(req.destination_id or "")
    if not o or not d:
        raise PlaceNotSearchable("place is not linked to a searchable city")
    return req.model_copy(update={"origin_id": o, "destination_id": d})


def is_interrupted(run: SearchRun, now: datetime) -> bool:
    return run.status == "running" and (run.heartbeat_at is None or now - run.heartbeat_at > STALE_AFTER)


async def get_run(db: AsyncSession, sess: AppSession, run_id: uuid.UUID) -> RunOut:
    found = await repo.get_run_owned(db, run_id, sess.id)
    if not found:
        raise NotFound("Search run not found.")
    run, ss = found
    interrupted = False
    if is_interrupted(run, clock.now()):
        await repo.mark_interrupted(db, run.id, clock.now())
        await db.commit()
        await db.refresh(run)
        interrupted = True
    interrupted = interrupted or run.error == "interrupted"
    opts = await repo.options_for_run(db, run.id) if run.status == "completed" else []
    return RunOut(
        id=run.id,
        search_session_id=ss.id,
        status=run.status,
        error=run.error,
        interrupted=interrupted,
        progress=[
            SegmentProgress(**{k: p.get(k) for k in SegmentProgress.model_fields if k in p})
            for p in run.progress or []
        ],
        options=[option_out(o, ss.is_demo) for o in opts],
        explanation=(run.stats or {}).get("explanation"),
        stats={k: v for k, v in (run.stats or {}).items() if k != "explanation"},
        started_at=run.started_at,
        finished_at=run.finished_at,
    )


# ---------------------------------------------------------------- options


async def get_option(db: AsyncSession, sess: AppSession, option_id: uuid.UUID):
    found = await repo.get_option_owned(db, option_id, sess.id)
    if not found:
        raise NotFound("Option not found.")
    return found


def _leg_at(row: JourneyOption, seq: int) -> LegOption:
    legs = load_legs(row.legs)
    if not 1 <= seq <= len(legs):
        raise NotFound("Leg not found.")
    return legs[seq - 1]


def _leg_date(leg: LegOption, fallback):
    return leg.depart_at.astimezone(IST).date() if leg.depart_at else fallback


SORTS = {
    "departure": lambda o: (o.depart_at is None, o.depart_at or datetime.max.replace(tzinfo=IST)),
    "duration": lambda o: o.duration_min,
    "price": lambda o: o.price.min_minor if o.price else 10**12,
    "seats": lambda o: (
        -(o.attributes.seats_available.value or 0 if isinstance(o.attributes, BusAttributes) else 0)
    ),
}


async def alternatives(
    db: AsyncSession,
    row: JourneyOption,
    ss: SearchSession,
    run: SearchRun,
    seq: int,
    filters: str | None,
    sort: str = "departure",
    registry=None,
) -> AlternativesOut:
    registry = registry or get_registry()
    leg = _leg_at(row, seq)
    req = TripRequirements.model_validate(run.requirements_snapshot)
    ref = await get_ref(db)
    if leg.from_city not in ref.cities or leg.to_city not in ref.cities:
        raise NotFound("Leg cities are not in the reference data.")
    key = (leg.mode, leg.from_city, leg.to_city, _leg_date(leg, req.depart_date))
    pax = req.passengers.total if req.passengers else 1
    sr = (await engine.run_lookups([key], ref, registry, ss.is_demo, pax))[key]
    f = facets.parse_filters(filters)
    keyf = SORTS.get(sort, SORTS["departure"])
    real = sorted(facets.apply(sr.real, f) if f else sr.real, key=keyf)
    sim = sorted(facets.apply(sr.simulated, f) if f else sr.simulated, key=keyf) if ss.is_demo else []
    groups = [AlternativeGroup(kind="real", options=[leg_out(o, seq) for o in real])]
    if sr.handoff_links:
        groups.append(AlternativeGroup(kind="handoff", links=[HandoffLink(**h) for h in sr.handoff_links]))
    if ss.is_demo:
        groups.append(
            AlternativeGroup(
                kind="simulated",
                label=SIM_GROUP_LABEL.get(str(leg.mode), "Demo inventory, not real"),
                options=[leg_out(o, seq) for o in sim],
            )
        )
    fc = facets.compute(sr.real + (sr.simulated if ss.is_demo else [])) if leg.mode == Mode.BUS else []
    return AlternativesOut(
        leg_seq=seq,
        mode=str(leg.mode),
        groups=groups,
        facets=fc,
        facets_note=LIVE_BUS_FACETS_NOTE if (leg.mode == Mode.BUS and not fc) else None,
        notes=list(dict.fromkeys(sr.notes)),
    )


def google_flights_url(leg: LegOption) -> str:
    frm, to = leg.from_loc.split(":")[-1], leg.to_loc.split(":")[-1]
    d = leg.depart_at.astimezone(IST).date().isoformat() if leg.depart_at else ""
    return f"https://www.google.com/travel/flights?q=Flights%20from%20{frm}%20to%20{to}%20on%20{d}"


async def handoff_links(row: JourneyOption, seq: int, registry=None) -> HandoffLinksOut:
    registry = registry or get_registry()
    leg = _leg_at(row, seq)
    if leg.is_simulated:
        raise Conflict("Simulated listings have no supplier site; book them in the demo.")
    if leg.offer_provider_id == "ignav" and leg.offer_id:
        try:
            links = await registry.flight_search.booking_links(leg.offer_id)
            if links:
                return HandoffLinksOut(leg_seq=seq, links=[HandoffLink(**x) for x in links])
            note = "No booking link returned for this fare; search it on Google Flights."
        except QuotaExhausted:
            note = "Live booking-link quota reached; search this flight on Google Flights instead."
        except Exception as e:  # noqa: BLE001
            note = f"Booking links unavailable ({type(e).__name__}); search this flight on Google Flights."
        return HandoffLinksOut(
            leg_seq=seq,
            links=[HandoffLink(title="Search on Google Flights", url=google_flights_url(leg))],
            note=note,
        )
    if leg.mode == Mode.FLIGHT:
        url = leg.handoff_url or google_flights_url(leg)
        return HandoffLinksOut(leg_seq=seq, links=[HandoffLink(title="Open on Google Flights", url=url)])
    if leg.mode == Mode.TRAIN:
        from app.providers.trains.datameet import IRCTC_URL

        c = handoff_card(leg.model_dump(mode="json"))
        return HandoffLinksOut(
            leg_seq=seq,
            links=[HandoffLink(**x) for x in c["links"]]
            or [HandoffLink(title="Search on IRCTC", url=IRCTC_URL)],
            details=c["details"],
            note=c["note"],
        )
    if leg.mode == Mode.BUS:
        return HandoffLinksOut(
            leg_seq=seq,
            links=[HandoffLink(**h) for h in bus_route_links(leg.from_city, leg.to_city)],
            details=handoff_card(leg.model_dump(mode="json"))["details"],
            note="Route pages list that day's operators; pick the date there. Home pages are fallbacks.",
        )
    return HandoffLinksOut(
        leg_seq=seq, links=[], provenance=str(Provenance.UNAVAILABLE), note="No supplier link."
    )


# ---------------------------------------------------------------- leg swap (§9.2, P7)


async def swap_leg(
    db: AsyncSession,
    row: JourneyOption,
    ss: SearchSession,
    run: SearchRun,
    seq: int,
    option_ref: str,
    registry=None,
) -> dict[str, Any]:
    """Replace leg `seq` with one of its alternatives and re-evaluate the whole itinerary deterministically.
    Feasible → a new option derived from this one; otherwise the violations, and nothing is stored."""
    from app.route_engine import feasibility, ranking, scoring
    from app.route_engine.buffers import SAFE_MARGIN, required_buffer
    from app.route_engine.combine import JoinContext, build_transfers, schedule

    registry = registry or get_registry()
    legs = load_legs(row.legs)
    old = _leg_at(row, seq)
    req = TripRequirements.model_validate(run.requirements_snapshot)
    ref = await get_ref(db)
    key = (old.mode, old.from_city, old.to_city, _leg_date(old, req.depart_date))
    pax = req.passengers.total if req.passengers else 1
    sr = (await engine.run_lookups([key], ref, registry, ss.is_demo, pax))[key]
    pool = sr.real + (sr.simulated if ss.is_demo else [])
    new = next((o for o in pool if o.option_ref == option_ref), None)
    if new is None:
        raise NotFound("That alternative is no longer offered; reload the alternatives.")
    if new.is_flexible:
        if seq > 1:
            prev = legs[seq - 2]
            tr, _ = ref.transfer(prev.to_loc, new.from_loc)
            new = schedule(
                new,
                prev.arrive_at
                + timedelta(
                    minutes=required_buffer(prev, new, tr, prev.to_loc == new.from_loc) + SAFE_MARGIN
                ),
            )
        elif seq < len(legs) and legs[seq].depart_at:
            nxt = legs[seq]
            tr, _ = ref.transfer(new.to_loc, nxt.from_loc)
            arrive = nxt.depart_at - timedelta(
                minutes=required_buffer(new, nxt, tr, new.to_loc == nxt.from_loc)
            )
            new = schedule(new, arrive - timedelta(minutes=new.duration_min))
        else:
            new = schedule(new, datetime.combine(req.depart_date, req.depart_window.from_, tzinfo=IST))
    legs[seq - 1] = new
    ctx = JoinContext(req=req, depart_date=req.depart_date, transfer=ref.transfer, egress=ref.egress)
    it = Itinerary(legs=tuple(legs), template=f"swap:{row.signature[:12]}")
    it.transfers = build_transfers(it.legs, ctx)
    it.metrics = scoring.compute(it, pax, clock.now(), ref.egress)
    violations = feasibility.check(it, req, it.metrics.arrive_city_centre_at)
    hard = feasibility.hard_violations(violations)
    out = {
        "option": None,
        "violations": [
            {"code": v.code, "hard": v.hard, "message": v.message, "params": v.params} for v in violations
        ],
    }
    if hard:
        return out
    it.reasons = ranking.reasons_for(it, None, req)
    it.label, it.score = "alternative", float(row.score)
    new_row = option_row(run.id, it, row.rank)
    new_row.derived_from_option_id = row.id
    db.add(new_row)
    await db.commit()
    out["option"] = option_out(new_row, ss.is_demo)
    return out


async def option_detail(db: AsyncSession, row: JourneyOption, is_demo: bool) -> OptionOut:
    """Option + last-mile cab suggestions (§4.11), computed from reference coordinates at read time."""
    from app.route_engine import lastmile
    from app.schemas.search import CabSuggestionOut

    out = option_out(row, is_demo)
    ref = await get_ref(db)
    out.last_mile = [
        CabSuggestionOut(
            where=s.where,
            after_leg_seq=s.after_leg_seq,
            from_loc=s.from_loc,
            to_loc=s.to_loc,
            road_km=s.road_km,
            duration_min=s.duration_min,
            fare=Money(min_minor=s.fare.min_minor, max_minor=s.fare.max_minor),
            provenance=str(s.provenance),
            map_url=s.map_url,
        )
        for s in lastmile.suggest(load_legs(row.legs), ref.coords)
    ]
    return out
