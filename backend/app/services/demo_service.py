"""Demo Mode (§11): packaged scenarios, fault arming, disruption injection, reset. Every endpoint here is
Demo-only (session in Demo Mode AND journey.is_demo); simulated outcomes stay labelled SIMULATED.

start_scenario builds a real search on the nearest date with cached flight prices for the scenario's own
corridor (cached prices keep their CACHED label and fetch date; scenario searches never call a live flight API),
picks the option the scenario describes, creates the journey (+ hotel), fills placeholder traveller names
("Demo traveller N"), pre-books the listed legs through the simulators and arms faults.
When no cached flight fits, a scenario with a `fallback_option` runs on that option instead (e.g. a timetabled
train, booked through the simulator like every demo leg) and says so in its start event (D-042); otherwise it fails
honestly with NOT_READY. No flight, price or seat is invented.
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.db_models import AppSession, DemoFault, DemoScenario, Journey, JourneyTraveller, SearchRun
from app.domain.enums import Mode
from app.domain.models import Passengers, TripRequirements
from app.domain.provenance import CACHE_MAX_AGE
from app.errors import DemoIsolationError, DemoOnly, NotFound, NotReady, ValidationFailed
from app.providers.flights.search import MAX_AIRPORT_PAIRS
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo
from app.route_engine import engine, ranking
from app.services import search_service

ROOT = Path(__file__).resolve().parents[2]
WARM_OFFSETS = (7, 14, 21)
DATE_TRIES = 2  # cached flight dates tried before the fallback option (each try is one engine search)
FALLBACK_REASON = (
    "No cached flight prices fit this corridor, so the scenario runs on its fallback route instead"
)


def _yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "data" / "seeds" / name).read_text(encoding="utf-8"))


def corridors() -> dict[str, dict]:
    return {c["id"]: c for c in _yaml("demo_corridors.yaml")["corridors"]}


def scenarios_from_yaml() -> list[dict]:
    return sorted(_yaml("demo_scenarios.yaml")["scenarios"], key=lambda s: s.get("sort_order", 0))


async def list_scenarios(db: AsyncSession) -> list[dict]:
    rows = (await db.execute(select(DemoScenario).order_by(DemoScenario.sort_order))).scalars().all()
    src = [{"id": r.id, "title": r.title, "description": r.description, "setup": r.setup} for r in rows] or [
        {
            "id": s["id"],
            "title": s["title"],
            "description": " ".join(s["description"].split()),
            "setup": s["setup"],
        }
        for s in scenarios_from_yaml()
    ]
    cs = corridors()
    return [
        {
            "id": s["id"],
            "title": s["title"],
            "description": s["description"],
            "origin_id": cs.get(s["setup"]["corridor"], {}).get("origin"),
            "destination_id": cs.get(s["setup"]["corridor"], {}).get("destination"),
        }
        for s in src
    ]


def _scenario(sid: str) -> dict:
    for s in scenarios_from_yaml():
        if s["id"] == sid:
            return s
    raise NotFound("Scenario not found.")


async def corridor_flight_dates(db: AsyncSession, ref, cor: dict, today: date) -> list[date]:
    """Future dates (ascending) on which every flight segment of this corridor has cached prices that a search
    would still serve (D-042). Before, the earliest cached date of any route was used, so a corridor often got a
    date on which its own flights were not cached and no option matched."""
    segs = cor.get("flight_segments") or []
    if not segs:
        return []
    common: set[date] | None = None
    for a, b in segs:
        q = ref.leg_query(Mode.FLIGHT, a, b, today, False, 1)
        pairs = [(o, d) for o in q.origin_codes for d in q.destination_codes if o != d][:MAX_AIRPORT_PAIRS]
        if not pairs:
            return []
        params: dict[str, Any] = {"t": today, "now": clock.now(), "fresh": clock.now() - CACHE_MAX_AGE}
        ors = []
        for i, (o, d) in enumerate(pairs):
            params[f"o{i}"], params[f"d{i}"] = o, d
            ors.append(f"(query->>'from' = :o{i} AND query->>'to' = :d{i})")
        rows = await db.execute(
            text(
                "SELECT DISTINCT (query->>'date')::date FROM provider_cache "
                "WHERE provider_id IN ('ignav','serpapi_flights') AND expires_at > :now AND fetched_at > :fresh "
                "AND query->>'pax' = '1' AND (query->>'date')::date > :t AND (" + " OR ".join(ors) + ")"
            ),
            params,
        )
        found = {r[0] for r in rows}
        common = found if common is None else common & found
    return sorted(common or ())


def _matches(opt_legs: list[dict], want: dict) -> bool:
    legs = sorted(opt_legs, key=lambda x: x["seq"])
    return _wanted([x["leg"]["mode"] for x in legs], bool(legs[0]["leg"].get("is_simulated")), want)


def _wanted(modes: list[str], first_sim: bool, want: dict) -> bool:
    if modes != want.get("modes", modes):
        return False
    return not (want.get("first_leg_simulated") and not first_sim)


def _it_matches(it, want: dict) -> bool:
    return _wanted([str(leg.mode) for leg in it.legs], it.legs[0].is_simulated, want)


def pick_option(res, req: TripRequirements, want: dict):
    """The scenario's itinerary: a shown card if one fits, else the earliest fitting itinerary the engine built
    (ranking keeps one card per route shape, so e.g. a simulated bus loses its card to the same road estimate).
    Returns (cards to store, chosen itinerary or None). The cards are the normal search's, unchanged."""
    cards = list(res.itineraries)
    hit = next((it for it in cards if _it_matches(it, want)), None)
    if hit is None:
        extra = sorted(
            (it for it in res.candidates if _it_matches(it, want) and it.depart_at),
            key=lambda it: (it.depart_at, it.metrics.duration_min, it.signature),
        )
        if extra:
            hit = extra[0]
            hit.label = "alternative"
            hit.reasons = ranking.reasons_for(hit, None, req)
            cards.append(hit)
    return cards, hit


def _cache_only(registry):
    """The same registry, but flight lookups serve cached prices only: a scenario never spends live quota and
    gives the same result for the same cache (D-042)."""
    r = copy.copy(registry)
    fs = copy.copy(registry.flight_search)
    fs.allow_live = False
    r.flight_search = fs
    return r


@dataclass
class ScenarioPlan:
    day: date
    res: Any
    rows: list
    chosen: Any
    fallback: bool


async def plan_scenario(
    db: AsyncSession, setup: dict, cor: dict, run_id: uuid.UUID, registry
) -> ScenarioPlan:
    """Search the corridor and pick the scenario's option: cached flight dates first, then the fallback option.
    Nothing is written; the caller stores the plan's rows."""
    today = clock.now().date()
    ref = await search_service.get_ref(db)
    want = setup["option"]
    attempts: list[tuple[date, dict, bool]] = []
    if "FLIGHT" in want.get("modes", []):
        attempts = [(d, want, False) for d in (await corridor_flight_dates(db, ref, cor, today))[:DATE_TRIES]]
    else:
        attempts = [(today + timedelta(days=WARM_OFFSETS[0]), want, False)]
    if setup.get("fallback_option"):
        attempts.append((today + timedelta(days=WARM_OFFSETS[0]), setup["fallback_option"], True))
    if not attempts:
        raise NotReady(
            "Demo flight prices for this corridor are not cached yet; run scripts/warm_flight_cache.py, then retry.",
            details={"reason": "FLIGHT_CACHE_EMPTY"},
        )
    search_reg = _cache_only(registry)
    plan: ScenarioPlan | None = None
    for d, opt, fallback in attempts:
        req = _requirements(cor, d)
        creq = search_service.to_city_requirements(req, ref)
        res = await engine.search(creq, ref, search_reg, True, clock.now())
        cards, hit = pick_option(res, creq, opt)
        rows = [search_service.option_row(run_id, it, i + 1) for i, it in enumerate(cards)]
        match = rows[cards.index(hit)] if hit is not None else None
        plan = ScenarioPlan(d, res, rows, match, fallback)
        if match is not None:
            break
    assert plan is not None
    return plan


def _requirements(cor: dict, d: date) -> TripRequirements:
    return TripRequirements(
        origin_id=cor["origin"],
        destination_id=cor["destination"],
        depart_date=d,
        passengers=Passengers(adults=1, children=0),
    )


async def start_scenario(db: AsyncSession, sess: AppSession, scenario_id: str, registry=None) -> Journey:
    if not sess.demo_mode:
        raise DemoOnly()
    sc = _scenario(scenario_id)
    setup = sc["setup"]
    cor = corridors()[setup["corridor"]]
    from app.providers.registry import get_registry

    registry = registry or get_registry()
    run_id = uuid.uuid4()
    plan = await plan_scenario(db, setup, cor, run_id, registry)
    d = plan.day
    req = _requirements(cor, d)
    ss = await search_service.create_search_session(db, sess, requirements=req)
    now = clock.now()
    run = SearchRun(
        id=run_id,
        search_session_id=ss.id,
        requirements_version=ss.requirements_version,
        requirements_snapshot=req.model_dump(mode="json", by_alias=True),
        status="running",
        progress=[],
        stats={"scenario": scenario_id, "fallback": plan.fallback},
        heartbeat_at=now,
        started_at=now,
    )
    db.add(run)
    await db.flush()
    for r in plan.rows:
        db.add(r)
    run.status, run.finished_at = "completed", clock.now()
    run.progress = [engine.segment_progress(r) for r in plan.res.segments.values()]
    ss.status = "results"
    await db.commit()
    chosen = plan.chosen
    if chosen is None:
        raise NotReady(
            "No option on this corridor matches the scenario on the searched dates; try another scenario.",
            details={"reason": "NO_MATCHING_OPTION", "date": d.isoformat()},
        )
    hotel = None
    if setup.get("hotel"):
        hotel = await _first_hotel(cor["destination"], chosen, registry)
    from app.services import journey_service

    j = await journey_service.create(db, sess, chosen.id, hotel)
    await jrepo.replace_travellers(
        db,
        j.id,
        [
            JourneyTraveller(
                id=uuid.uuid4(),
                journey_id=j.id,
                idx=i,
                full_name=f"Demo traveller {i + 1}",
                age=None,
                traveller_type="adult",
            )
            for i in range(j.passengers)
        ],
    )
    for f in sc.get("faults", []):
        if f["operation"] == "disrupt":
            continue  # armed by the presenter ("Disrupt leg now") or as a scheduled fault
        await arm(
            db,
            j,
            f["leg"],
            f["operation"],
            f["fault_type"],
            f.get("params") or {},
            f.get("remaining_uses", 1),
            None,
            commit=False,
        )
    await brepo.add_event(
        db,
        j.id,
        "DEMO_SCENARIO_STARTED",
        "demo_injector",
        payload={"scenario": scenario_id, "date": d.isoformat()}
        | ({"fallback": True, "reason": FALLBACK_REASON} if plan.fallback else {}),
    )
    await db.commit()
    pre = [int(x) for x in setup.get("prebook_legs", [])]
    if pre:
        await _prebook(db, j, pre)
    return j


async def _first_hotel(city_id: str, chosen, registry) -> dict | None:
    from app.providers.simulated.hotel_rooms import room_offers
    from app.route_engine.timetable import IST

    props = await registry.real["osm_hotels"].properties(city_id, None, 5)
    if not props:
        return None
    last = sorted(chosen.legs, key=lambda x: x["seq"])[-1]["leg"]
    from datetime import datetime

    ci = datetime.fromisoformat(last["arrive_at"]).astimezone(IST).date()
    co = ci + timedelta(days=2)
    offers = room_offers(props[0], ci, co)
    return {
        "hotel_id": props[0].id,
        "room_offer_ref": offers[0]["offer_ref"] if offers else None,
        "check_in": ci,
        "check_out": co,
    }


async def _prebook(db: AsyncSession, j: Journey, seqs: list[int]) -> None:
    """Pre-book legs through the simulator in one BOOK Saga (scarcity order), like a user's book-all."""
    from app.booking import runner
    from app.booking import saga as saga_mod
    from app.booking.orchestrator import _attempt_no

    legs = [
        x
        for x in await jrepo.legs(db, j.id, active_only=True)
        if x.seq in seqs and x.booking_mode == "SIMULATED"
    ]
    if not legs:
        return
    now = clock.now()
    saga = await saga_mod.create(db, j.id, "BOOK", {"type": "demo_prebook"}, now)
    for i, leg in enumerate(sorted(legs, key=lambda x: (saga_mod.SCARCITY.get(x.mode, 9), x.seq)), start=1):
        saga_mod.add_step(
            db,
            saga,
            i,
            "BOOK_LEG",
            leg.id,
            saga_mod.step_key(j.id, leg.id, "BOOK_LEG", await _attempt_no(db, leg, "BOOK_LEG")),
            now,
        )
    await db.commit()
    await runner.run()  # settle now so the scenario opens with these legs confirmed


async def owned_demo(db: AsyncSession, sess: AppSession, journey_id: uuid.UUID) -> Journey:
    if not sess.demo_mode:
        raise DemoOnly()
    j = await jrepo.get_owned(db, journey_id, sess.id)
    if j is None:
        raise NotFound("Journey not found.")
    if not j.is_demo:
        raise DemoIsolationError("Faults and disruptions apply only to demo journeys.")
    return j


async def arm(
    db: AsyncSession,
    j: Journey,
    leg_seq: int,
    operation: str,
    fault_type: str,
    params: dict[str, Any],
    uses: int,
    due_in_minutes: int | None,
    commit: bool = True,
) -> DemoFault:
    if not j.is_demo:
        raise DemoIsolationError()
    if fault_type == "DISRUPT_AFTER_CONFIRM":
        operation = "disrupt"
        if due_in_minutes is None:
            raise ValidationFailed("A disruption fault needs due_in_minutes (or use 'Disrupt leg now').")
    f = DemoFault(
        id=uuid.uuid4(),
        journey_id=j.id,
        target={"leg_seq": leg_seq, "operation": operation},
        fault_type=fault_type,
        params=params,
        remaining_uses=uses,
        due_at=clock.now() + timedelta(minutes=due_in_minutes) if due_in_minutes is not None else None,
        created_at=clock.now(),
    )
    db.add(f)
    await brepo.add_event(
        db,
        j.id,
        "DEMO_FAULT_ARMED",
        "demo_injector",
        payload={"leg_seq": leg_seq, "operation": operation, "fault_type": fault_type, "uses": uses},
    )
    if commit:
        await db.commit()
    return f


async def disrupt_now(db: AsyncSession, j: Journey, leg_id: uuid.UUID) -> None:
    from app.domain.enums import LegStatus as S
    from app.services import due

    leg = await jrepo.leg(db, leg_id, j.id)
    if leg is None:
        raise NotFound("Leg not found.")
    if leg.status != S.CONFIRMED:
        from app.errors import LegNotBookable

        raise LegNotBookable("Only a confirmed leg can be disrupted.", details={"status": leg.status})
    await due.disrupt_leg(db, j, leg, actor="demo_injector", reason="Operator cancelled the service (demo)")


async def reset(db: AsyncSession, sess: AppSession) -> int:
    if not sess.demo_mode:
        raise DemoOnly()
    res = await db.execute(delete(Journey).where(Journey.session_id == sess.id, Journey.is_demo.is_(True)))
    await db.commit()
    return res.rowcount or 0
