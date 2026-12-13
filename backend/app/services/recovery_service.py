"""Recovery cases (§6.7, §6.9, P4). Deterministic: options come from the anchored search and stored fare
rules; an LLM may only reword the explanation (P5). One open case per journey; a second failure attaches.

Lifecycle: OPEN (options generated lazily on the next read) → OPTIONS_READY → [AWAITING_APPROVAL] → EXECUTING
→ RESOLVED (or ABANDONED). Executing supersedes any active Saga and runs a RECOVERY Saga:
CANCEL_BOOKING (compensation) steps first, then BOOK_LEG for each replacement leg. The old leg becomes
REPLACED (linked to its replacement) only once it is FAILED, DISRUPTED or CANCELLED, so a failed
cancellation pauses the Saga before anything new is booked (no paying twice).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.booking import approvals as appr
from app.booking import saga as saga_mod
from app.booking import steps as steps_mod
from app.db_models import Approval, Booking, Journey, JourneyLeg, LegDependency, RecoveryCase
from app.domain.enums import LegStatus as S
from app.domain.enums import Mode
from app.domain.models import LegOption
from app.domain.state_machine import LegEvent as E
from app.errors import ApprovalRequired, Conflict, NotFound, OptionStale
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo
from app.repositories import saga as saga_repo
from app.route_engine import anchored
from app.route_engine.timetable import IST

log = structlog.get_logger()

CANCELLABLE = (S.CONFIRMED, S.DISRUPTED)
BROKEN = (S.FAILED, S.DISRUPTED)
MAX_REBOOK_OPTIONS = 3


# ------------------------------------------------------------------ open / attach


async def open_case(
    db: AsyncSession, journey: Journey, trigger_leg_id: uuid.UUID, reason: str
) -> RecoveryCase:
    now = clock.now()
    case = await jrepo.open_case(db, journey.id)
    if case is not None:
        if case.status in ("OPEN", "OPTIONS_READY"):
            case.status, case.options, case.updated_at = "OPEN", [], now  # regenerate with every affected leg
        await brepo.add_event(
            db,
            journey.id,
            "RECOVERY_CASE_ATTACHED",
            "system",
            leg_id=trigger_leg_id,
            payload={"case_id": str(case.id), "reason": reason},
        )
        await db.commit()
        return case
    active = await saga_repo.active_saga(db, journey.id)
    if active is not None and active.status in ("RUNNING", "PAUSED") and active.kind == "BOOK":
        await saga_mod.supersede(db, active, now, "disruption")
    ev = await brepo.add_event(
        db, journey.id, "RECOVERY_CASE_OPENED", "system", leg_id=trigger_leg_id, payload={"reason": reason}
    )
    case = RecoveryCase(
        id=uuid.uuid4(),
        journey_id=journey.id,
        saga_id=active.id if active else None,
        trigger_event_id=ev.id,
        status="OPEN",
        options=[],
        created_at=now,
        updated_at=now,
    )
    db.add(case)
    from app.services import due

    await db.flush()
    await due.refresh_status(db, journey)
    await db.commit()
    return case


# ------------------------------------------------------------------ options


def _snap_leg(snap: dict) -> LegOption | None:
    try:
        return LegOption.model_validate(
            {k: v for k, v in snap.items() if k not in ("property", "room", "service_id")}
        )
    except Exception:  # noqa: BLE001 — stays are not LegOptions
        return None


def _price_min(snap: dict | None) -> int:
    p = (snap or {}).get("price") or {}
    return int(p.get("min_minor") or 0)


def _option_id(*parts: str) -> str:
    return "opt_" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def _fees(db_bookings: dict, legs: list[JourneyLeg]) -> tuple[int | None, list[dict]]:
    from app.booking.orchestrator import estimate_cancel

    total, items = 0, []
    for leg in legs:
        est = estimate_cancel(db_bookings.get(leg.active_booking_id), leg)
        items.append({"leg_id": str(leg.id), "seq": leg.seq, **est})
        if est["fee_minor"] is None:
            total = None
        elif total is not None:
            total += est["fee_minor"]
    return total, items


async def _ref():
    from app.db import session_scope
    from app.services.search_service import get_ref

    async with session_scope() as db:
        return await get_ref(db)


def _change_book(leg: JourneyLeg, snap: dict) -> dict:
    return {"action": "REPLACE_LEG", "leg_id": str(leg.id), "leg_seq": leg.seq, "offer_snapshot": snap}


def _change_cancel(leg: JourneyLeg) -> dict:
    return {
        "action": "CANCEL_BOOKING",
        "leg_id": str(leg.id),
        "leg_seq": leg.seq,
        "booking_id": str(leg.active_booking_id),
    }


def _feas(a: anchored.Anchored) -> dict:
    return {"risk_level": str(a.risk), "margin_min": a.margin_min}


def _prov_summary(snaps: list[dict]) -> tuple[str, bool]:
    from app.domain.provenance import summary

    legs = [x for x in (_snap_leg(s) for s in snaps) if x is not None]
    sim = any(s.get("is_simulated") for s in snaps)
    if not legs:
        return ("SIMULATED" if sim else "STATIC"), sim
    label, contains = summary(legs)
    return str(label), contains or sim


async def generate(
    db: AsyncSession, journey: Journey, case: RecoveryCase, registry=None, ref=None
) -> RecoveryCase:
    from app.providers.registry import get_registry

    registry = registry or get_registry()
    ref = ref or await _ref()
    legs = await jrepo.legs(db, journey.id, active_only=True)
    bookings = {b.id: b for b in await jrepo.bookings_for_legs(db, [x.id for x in legs])}
    broken = sorted([x for x in legs if x.status in BROKEN], key=lambda x: x.seq)
    now = clock.now()
    options: list[dict] = []
    if broken:
        target = broken[0]
        idx = legs.index(target)
        prev = legs[idx - 1] if idx > 0 else None
        nxt = legs[idx + 1] if idx + 1 < len(legs) else None
        snap = target.offer_snapshot or {}
        old = _snap_leg(snap)
        next_opt = _snap_leg(nxt.offer_snapshot) if nxt and nxt.kind == "transport" else None
        day = (target.depart_at or now).astimezone(IST).date()
        earliest = now + timedelta(minutes=60)
        if prev and prev.arrive_at:
            earliest = max(earliest, prev.arrive_at + timedelta(minutes=30))
        day_start = datetime.combine(day, time(0, 0), tzinfo=IST)
        depart_after = max(earliest, day_start)
        exclude = {snap.get("option_ref")} if snap.get("option_ref") else set()
        # (1) rebook the broken leg the same day, still making the next fixed leg
        if old is not None:
            alts = await anchored.find_alternatives(
                ref,
                registry,
                mode=None,
                from_city=old.from_city,
                to_city=old.to_city,
                dates=[day],
                is_demo=journey.is_demo,
                pax=journey.passengers,
                depart_after=depart_after,
                next_leg=next_opt,
                exclude_refs=exclude,
                limit=MAX_REBOOK_OPTIONS,
            )
            for a in alts:
                o = a.option.model_dump(mode="json")
                label, sim = _prov_summary([o])
                options.append(
                    {
                        "id": _option_id(str(case.id), "rebook", a.option.option_ref),
                        "kind": "REBOOK_LEG",
                        "title": f"Take {a.option.service_name or a.option.mode} at {a.option.depart_at.astimezone(IST):%H:%M}",
                        "changes": [_change_book(target, o)],
                        "cost_delta_minor": _price_min(o) * journey.passengers
                        - (target.price_min_minor or 0) * journey.passengers,
                        "fees_minor": 0,
                        "fee_items": [],
                        "arrival_change_min": int(
                            (a.option.arrive_at - target.arrive_at).total_seconds() // 60
                        )
                        if target.arrive_at
                        else None,
                        "feasibility": _feas(a),
                        "requires_approval": False,
                        "provenance_summary": label,
                        "contains_simulated": sim,
                        "booking": "handoff"
                        if o.get("offer_provider_id") == "road_estimate" or not journey.is_demo
                        else "simulated",
                    }
                )
        # (2) shift: broken leg next day, downstream legs re-planned after it (cancel confirmed ones)
        if old is not None and nxt is not None:
            shifted = await _shift_option(
                db, journey, case, legs, idx, old, day, ref, registry, bookings, exclude
            )
            if shifted:
                options.append(shifted)
        # (3) cancel everything still booked
        to_cancel = [x for x in legs if x.status in CANCELLABLE and x.active_booking_id]
        if to_cancel:
            fees, items = _fees(bookings, to_cancel)
            options.append(
                {
                    "id": _option_id(str(case.id), "cancel_all"),
                    "kind": "CANCEL_ALL",
                    "title": "Cancel the whole trip",
                    "changes": [_change_cancel(x) for x in to_cancel],
                    "cost_delta_minor": None,
                    "fees_minor": fees,
                    "fee_items": items,
                    "arrival_change_min": None,
                    "feasibility": {"risk_level": None, "margin_min": None},
                    "requires_approval": any(x.status in CANCELLABLE for x in to_cancel),
                    "provenance_summary": "SIMULATED" if journey.is_demo else "STATIC",
                    "contains_simulated": journey.is_demo,
                    "booking": "cancel",
                }
            )
    order = {"SAFE": 0, "TIGHT": 1, "RISKY": 2, None: 3}
    rec = None
    for kind in ("REBOOK_LEG", "SHIFT_DAY", "CANCEL_ALL"):
        cands = [o for o in options if o["kind"] == kind and o["feasibility"].get("risk_level") != "RISKY"]
        if cands:
            rec = sorted(cands, key=lambda o: order[o["feasibility"].get("risk_level")])[0]
            break
    for o in options:
        o["recommended"] = rec is not None and o["id"] == rec["id"]
    text = explanation(broken[0] if broken else None, options, rec)
    options, text = await _advisor_wording(options, text)
    case.options = options
    case.options_generated_at = now
    case.recommendation_text = text
    case.status = "OPTIONS_READY"
    case.updated_at = now
    await db.commit()
    return case


async def _shift_option(
    db, journey, case, legs, idx, old, day, ref, registry, bookings, exclude
) -> dict | None:
    target = legs[idx]
    nd = day + timedelta(days=1)
    start = datetime.combine(nd, time(0, 0), tzinfo=IST)
    first = await anchored.find_alternatives(
        ref,
        registry,
        mode=None,
        from_city=old.from_city,
        to_city=old.to_city,
        dates=[nd],
        is_demo=journey.is_demo,
        pax=journey.passengers,
        depart_after=start,
        next_leg=None,
        exclude_refs=exclude,
        limit=1,
    )
    if not first:
        return None
    changes = [_change_book(target, first[0].option.model_dump(mode="json"))]
    new_snaps = [changes[0]["offer_snapshot"]]
    arrive = first[0].option.arrive_at
    cancel_legs, risk = [], first[0].risk
    for leg in legs[idx + 1 :]:
        if leg.kind == "stay":
            snap = await _shifted_stay(leg, journey, arrive)
            if snap is None:
                return None
        else:
            lo = _snap_leg(leg.offer_snapshot)
            if lo is None:
                return None
            alts = await anchored.find_alternatives(
                ref,
                registry,
                mode=None,
                from_city=lo.from_city,
                to_city=lo.to_city,
                dates=[arrive.astimezone(IST).date(), arrive.astimezone(IST).date() + timedelta(days=1)],
                is_demo=journey.is_demo,
                pax=journey.passengers,
                depart_after=arrive + timedelta(minutes=120),
                next_leg=None,
                exclude_refs={lo.option_ref},
                limit=1,
            )
            if not alts:
                return None
            snap = alts[0].option.model_dump(mode="json")
            arrive = alts[0].option.arrive_at
            risk = max(risk, alts[0].risk, key=lambda r: {"SAFE": 0, "TIGHT": 1, "RISKY": 2}[str(r)])
        if leg.status in CANCELLABLE and leg.active_booking_id:
            cancel_legs.append(leg)
        changes.append(_change_book(leg, snap))
        new_snaps.append(snap)
    fees, items = _fees(bookings, cancel_legs)
    label, sim = _prov_summary(new_snaps)
    old_cost = sum((x.price_min_minor or 0) for x in legs[idx:]) * journey.passengers
    new_cost = sum(_price_min(s) for s in new_snaps) * journey.passengers
    return {
        "id": _option_id(str(case.id), "shift", *[s.get("option_ref", "") for s in new_snaps]),
        "kind": "SHIFT_DAY",
        "title": f"Move the trip from leg {target.seq} to {nd:%a %d %b}",
        "changes": [_change_cancel(x) for x in cancel_legs] + changes,
        "cost_delta_minor": new_cost - old_cost,
        "fees_minor": fees,
        "fee_items": items,
        "arrival_change_min": int((arrive - legs[-1].arrive_at).total_seconds() // 60)
        if legs[-1].arrive_at
        else None,
        "feasibility": {"risk_level": str(risk), "margin_min": None},
        "requires_approval": bool(cancel_legs),
        "provenance_summary": label,
        "contains_simulated": sim,
        "booking": "simulated" if journey.is_demo else "handoff",
    }


async def _shifted_stay(leg: JourneyLeg, journey: Journey, arrive: datetime) -> dict | None:
    from app.services import hotel_service

    snap = leg.offer_snapshot or {}
    prop = snap.get("property") or {}
    if not prop.get("id") or not leg.depart_at or not leg.arrive_at:
        return None
    nights = max(1, (leg.arrive_at.astimezone(IST).date() - leg.depart_at.astimezone(IST).date()).days)
    ci = arrive.astimezone(IST).date()
    co = ci + timedelta(days=nights)
    room_ref = None
    if journey.is_demo and snap.get("room"):
        from app.providers.registry import get_registry
        from app.providers.simulated.hotel_rooms import room_offers

        p = await get_registry().real["osm_hotels"].store.get(prop["id"])
        if p is None:
            return None
        same = [r for r in room_offers(p, ci, co) if r["room_name"] == snap["room"]["room_name"]]
        if not same:
            return None
        room_ref = same[0]["offer_ref"]
    try:
        return await hotel_service.stay_snapshot(prop["id"], room_ref, ci, co, journey.is_demo)
    except Exception:  # noqa: BLE001
        return None


async def _advisor_wording(options: list[dict], text: str) -> tuple[list[dict], str]:
    """Recovery Advisor (LLM over option facts only); any failure keeps the deterministic text and order."""
    from app.agents.llm.router import get_router
    from app.agents.recovery_graph import reword

    router = get_router()
    if not options or not router.available():
        return options, text
    try:
        new_opts, new_text, used = await reword(router, options, text)
    except Exception:  # noqa: BLE001 — wording is optional
        log.warning("recovery_wording_failed")
        return options, text
    if not used or not new_text:
        return options, text
    return new_opts, new_text


def explanation(leg: JourneyLeg | None, options: list[dict], rec: dict | None) -> str:
    """Deterministic explanation; the Recovery Advisor (P5) may reword it without changing facts."""
    if leg is None:
        return "Nothing needs recovery right now."
    what = "was cancelled by the operator" if leg.status == S.DISRUPTED else "could not be booked"
    head = f"Leg {leg.seq} ({leg.mode.lower()}) {what}. Your other bookings are unchanged."
    if not options:
        return head + " No alternative was found in the data we can see; you can retry later or cancel."
    if rec is None:
        return head + " The only alternatives are risky; review them carefully."
    fe = rec["feasibility"]
    tail = f" We recommend “{rec['title']}”"
    if fe.get("risk_level"):
        tail += f": connection {fe['risk_level'].lower()}"
        if fe.get("margin_min") is not None:
            tail += f" with {fe['margin_min']} min to spare"
    if rec["requires_approval"]:
        tail += "; it cancels confirmed bookings, so you will be asked to approve the fees first"
    return head + tail + "."


# ------------------------------------------------------------------ read / choose


async def get_case(db: AsyncSession, sess_id: uuid.UUID, case_id: uuid.UUID) -> tuple[RecoveryCase, Journey]:
    row = (
        await db.execute(
            select(RecoveryCase, Journey)
            .join(Journey, Journey.id == RecoveryCase.journey_id)
            .where(RecoveryCase.id == case_id, Journey.session_id == sess_id)
        )
    ).first()
    if not row:
        raise NotFound("Recovery case not found.")
    return row[0], row[1]


async def read(db: AsyncSession, sess_id: uuid.UUID, case_id: uuid.UUID, registry=None) -> dict:
    from app.services import due

    case, journey = await get_case(db, sess_id, case_id)
    await due.process_due(db, journey, registry)
    await db.refresh(case)
    if case.status == "OPEN":
        case = await generate(db, journey, case, registry)
    trig = None
    if case.trigger_event_id:
        from app.db_models import BookingEvent

        ev = await db.get(BookingEvent, case.trigger_event_id)
        if ev:
            leg = await db.get(JourneyLeg, ev.leg_id) if ev.leg_id else None
            trig = {
                "type": "DISRUPTED" if leg and leg.status in (S.DISRUPTED,) else "BOOKING_FAILED",
                "leg_seq": leg.seq if leg else None,
                "reason": (ev.payload or {}).get("reason"),
                "at": ev.created_at,
            }
    return {
        "id": case.id,
        "journey_id": journey.id,
        "is_demo": journey.is_demo,
        "status": case.status,
        "options_generated_at": case.options_generated_at,
        "trigger": trig,
        "options": case.options or [],
        "recommended_option_id": next((o["id"] for o in case.options or [] if o.get("recommended")), None),
        "explanation": case.recommendation_text,
        "chosen_option_id": case.chosen_option_id,
        "approval_id": case.approval_id,
        "saga_id": case.saga_id,
    }


async def _revalidate(journey: Journey, option: dict, registry=None) -> None:
    """Re-check each new offer right before acting: still offered and not >5% dearer (§6.7)."""
    from app.providers.registry import get_registry

    registry = registry or get_registry()
    ref = await _ref()
    for ch in option["changes"]:
        if ch["action"] != "REPLACE_LEG":
            continue
        snap = ch["offer_snapshot"]
        if snap.get("mode") == "HOTEL" or snap.get("offer_provider_id") == "road_estimate":
            continue
        o = _snap_leg(snap)
        if o is None or o.depart_at is None:
            continue
        res = await anchored.engine.run_lookups(
            [(o.mode, o.from_city, o.to_city, o.depart_at.astimezone(IST).date())],
            ref,
            registry,
            journey.is_demo,
            journey.passengers,
        )
        found = None
        for r in res.values():
            for x in [*r.real, *(r.simulated if journey.is_demo else [])]:
                if x.option_ref == o.option_ref:
                    found = x
        if found is None:
            raise OptionStale("An offer in this option is no longer available; options were refreshed.")
        if appr.price_increase(_price_min(snap), found.price.min_minor if found.price else None):
            raise OptionStale("A price in this option went up more than 5%; options were refreshed.")


async def choose(
    db: AsyncSession, sess_id: uuid.UUID, case_id: uuid.UUID, option_id: str, registry=None
) -> dict:
    case, journey = await get_case(db, sess_id, case_id)
    if case.status not in ("OPTIONS_READY",):
        raise Conflict("This recovery case is not waiting for a choice.", details={"status": case.status})
    option = next((o for o in case.options or [] if o["id"] == option_id), None)
    if option is None:
        raise NotFound("Option not found.")
    try:
        await _revalidate(journey, option, registry)
    except OptionStale:
        case.status, case.options = "OPEN", []
        await db.commit()
        raise
    case.chosen_option_id = option_id
    await brepo.add_event(
        db,
        journey.id,
        "RECOVERY_OPTION_CHOSEN",
        "user",
        payload={"case_id": str(case.id), "option_id": option_id},
    )
    if option["requires_approval"]:
        summary = plan_summary(journey, case, option)
        a = appr.new_approval(journey.id, "RECOVERY_PLAN", summary, clock.now())
        db.add(a)
        await db.flush()
        case.approval_id, case.status = a.id, "AWAITING_APPROVAL"
        await db.commit()
        return {"status": case.status, "approval_id": a.id, "saga_id": None}
    saga = await execute(db, journey, case, option)
    await db.commit()
    from app.booking import runner

    runner.kick(registry)
    return {"status": case.status, "approval_id": None, "saga_id": saga.id}


def plan_summary(journey: Journey, case: RecoveryCase, option: dict) -> dict:
    return {
        "kind": "RECOVERY_PLAN",
        "journey_id": str(journey.id),
        "case_id": str(case.id),
        "option_id": option["id"],
        "title": option["title"],
        "cancel": [
            {"leg_id": c["leg_id"], "seq": c["leg_seq"], "booking_id": c["booking_id"]}
            for c in option["changes"]
            if c["action"] == "CANCEL_BOOKING"
        ],
        "fee_items": option.get("fee_items", []),
        "fees_minor": option.get("fees_minor"),
        "book": [
            {
                "leg_seq": c["leg_seq"],
                "option_ref": c["offer_snapshot"].get("option_ref"),
                "service_name": c["offer_snapshot"].get("service_name"),
                "depart_at": c["offer_snapshot"].get("depart_at"),
                "price_min_minor": _price_min(c["offer_snapshot"]),
            }
            for c in option["changes"]
            if c["action"] == "REPLACE_LEG"
        ],
        "cost_delta_minor": option.get("cost_delta_minor"),
    }


async def on_plan_approved(db: AsyncSession, journey: Journey, a: Approval) -> None:
    case = await db.get(RecoveryCase, uuid.UUID(a.summary["case_id"]))
    option = next((o for o in case.options or [] if o["id"] == a.summary["option_id"]), None)
    if option is None or case.status != "AWAITING_APPROVAL":
        raise ApprovalRequired("The recovery plan changed; choose an option again.")
    saga = await execute(db, journey, case, option, approval=a)
    a.saga_id = saga.id


async def on_plan_declined(db: AsyncSession, journey: Journey, a: Approval) -> None:
    case = await db.get(RecoveryCase, uuid.UUID(a.summary["case_id"]))
    if case and case.status == "AWAITING_APPROVAL":
        case.status, case.approval_id, case.chosen_option_id = "OPTIONS_READY", None, None


async def execute(
    db: AsyncSession, journey: Journey, case: RecoveryCase, option: dict, approval: Approval | None = None
):
    """Supersede the active Saga, then plan the RECOVERY Saga (cancels first, then replacement bookings)."""
    now = clock.now()
    active = await saga_repo.active_saga(db, journey.id)
    if active is not None:
        await saga_mod.supersede(db, active, now, "recovery plan chosen")
        await db.flush()
    saga = await saga_mod.create(
        db, journey.id, "RECOVERY", {"case_id": str(case.id), "option_id": option["id"]}, now
    )
    seq = 0
    for ch in option["changes"]:
        if ch["action"] != "CANCEL_BOOKING":
            continue
        leg = await db.get(JourneyLeg, uuid.UUID(ch["leg_id"]))
        if leg.status not in CANCELLABLE:
            continue
        if approval is None:
            raise ApprovalRequired()
        await steps_mod.leg_transition(
            db,
            journey,
            leg,
            E.CANCEL_REQUESTED,
            "user",
            saga_id=saga.id,
            payload={"approval_id": str(approval.id)},
        )
        await steps_mod.leg_transition(
            db,
            journey,
            leg,
            E.CANCEL_APPROVED,
            "user",
            saga_id=saga.id,
            payload={"approval_id": str(approval.id)},
        )
        seq += 1
        key = saga_mod.step_key(journey.id, leg.id, "CANCEL_BOOKING", seq + leg.version)
        saga_mod.add_step(
            db,
            saga,
            seq,
            "CANCEL_BOOKING",
            leg.id,
            key,
            now,
            approval_id=approval.id,
            is_compensation=True,
            max_attempts=4,
        )
    for ch in option["changes"]:
        if ch["action"] != "REPLACE_LEG":
            continue
        old = await db.get(JourneyLeg, uuid.UUID(ch["leg_id"]))
        from app.services.journey_service import leg_row

        new = leg_row(journey, old.seq, ch["offer_snapshot"], old.kind)
        new.is_active = (
            False  # activated when the old leg is FAILED/DISRUPTED/CANCELLED (see activate_replacement)
        )
        db.add(new)
        await db.flush()
        seq += 1
        key = saga_mod.step_key(journey.id, new.id, "BOOK_LEG", 1)
        st = saga_mod.add_step(
            db, saga, seq, "BOOK_LEG", new.id, key, now, result={"replaces_leg_id": str(old.id)}
        )
        if new.booking_mode == "HANDOFF":
            st.result = {**st.result, "handoff": True}
    case.saga_id, case.status, case.updated_at = saga.id, "EXECUTING", now
    await brepo.add_event(
        db,
        journey.id,
        "RECOVERY_SAGA_STARTED",
        "system",
        saga_id=saga.id,
        payload={"case_id": str(case.id), "option_id": option["id"], "steps": seq},
    )
    return saga


async def activate_replacement(
    db: AsyncSession, journey: Journey, new: JourneyLeg, old_id: uuid.UUID
) -> bool:
    """Leg replacement transaction: old → REPLACED (linked), new becomes active, dependencies rewired."""
    old = await db.get(JourneyLeg, old_id)
    if new.is_active:
        return True
    if old.status not in (S.FAILED, S.DISRUPTED, S.CANCELLED):
        return False
    await steps_mod.leg_transition(
        db,
        journey,
        old,
        E.REPLACED,
        "system",
        payload={"replaced_by": str(new.id)},
        replaced_by_leg_id=new.id,
        is_active=False,
    )
    await db.flush()
    new.is_active = True
    await db.flush()
    deps = (
        (
            await db.execute(
                select(LegDependency).where(
                    (LegDependency.upstream_leg_id == old.id) | (LegDependency.downstream_leg_id == old.id)
                )
            )
        )
        .scalars()
        .all()
    )
    for d in deps:
        up = new.id if d.upstream_leg_id == old.id else d.upstream_leg_id
        down = new.id if d.downstream_leg_id == old.id else d.downstream_leg_id
        await db.execute(
            delete(LegDependency).where(
                LegDependency.upstream_leg_id == d.upstream_leg_id,
                LegDependency.downstream_leg_id == d.downstream_leg_id,
            )
        )
        db.add(
            LegDependency(
                upstream_leg_id=up,
                downstream_leg_id=down,
                kind=d.kind,
                hub_location_id=d.hub_location_id,
                min_buffer_min=d.min_buffer_min,
            )
        )
    await brepo.add_event(
        db,
        journey.id,
        "LEG_REPLACED",
        "system",
        leg_id=new.id,
        payload={"old_leg_id": str(old.id), "seq": new.seq},
    )
    return True


async def maybe_resolve(db: AsyncSession, journey: Journey) -> None:
    """Case → RESOLVED once its Saga settled with nothing broken left; Saga failure keeps it open."""
    case = await jrepo.open_case(db, journey.id)
    if case is None or case.status != "EXECUTING" or case.saga_id is None:
        return
    from app.db_models import SagaExecution

    saga = await db.get(SagaExecution, case.saga_id)
    if saga.status == "COMPLETED":
        legs = await jrepo.legs(db, journey.id, active_only=True)
        if not any(x.status in BROKEN for x in legs):
            case.status, case.updated_at = "RESOLVED", clock.now()
            await brepo.add_event(
                db, journey.id, "RECOVERY_RESOLVED", "system", payload={"case_id": str(case.id)}
            )
    elif saga.status == "RECOVERY_NEEDED":
        case.status, case.options, case.updated_at = "OPEN", [], clock.now()  # regenerate from the new state


_ = (date, Booking, Mode, Any)
