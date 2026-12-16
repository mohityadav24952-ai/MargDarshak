"""Journeys (§6.1): create from an option (+ optional hotel stay), travellers, read model with allowed actions.

is_demo is copied from the search session at creation and never updated. In Demo Mode every leg except
road estimates is booked through a simulator (labelled "Demo booking, no ticket issued"); in Live Mode every
leg is a handoff. The offer snapshot keeps its real provenance either way.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.booking import dependencies as deps_mod
from app.db_models import AppSession, Booking, Journey, JourneyLeg, JourneyTraveller, LegDependency
from app.domain.enums import LegStatus as S
from app.domain.models import LegOption
from app.errors import NotFound, ValidationFailed
from app.repositories import booking as brepo
from app.repositories import journeys as jrepo
from app.repositories import saga as saga_repo
from app.repositories import search as srepo
from app.services import due, search_service
from app.services.handoff_service import card as handoff_card

ACTIONS = {
    S.NOT_STARTED: ["book"],
    S.FAILED: ["book"],
    S.HANDOFF_REQUIRED: ["handoff_open", "handoff_confirm"],
    S.AWAITING_EXTERNAL_CONFIRMATION: ["handoff_confirm"],
    S.CONFIRMED: ["cancel"],
    S.DISRUPTED: ["cancel"],
    S.CANCEL_FAILED: ["cancel"],
    S.CANCELLING: [],
}


def booking_mode_for(leg: dict, is_demo: bool) -> str:
    if leg.get("offer_provider_id") == "road_estimate":
        return "HANDOFF"
    if is_demo:
        return "SIMULATED"
    return (
        "HANDOFF"
        if leg.get("booking_mode") in (None, "SIMULATED", "HANDOFF", "NONE")
        else leg["booking_mode"]
    )


def _dt(v) -> datetime | None:
    if v is None or isinstance(v, datetime):
        return v
    return datetime.fromisoformat(v)


def _pax(req: dict) -> int:
    p = req.get("passengers") or {}
    return (
        max(1, int(p.get("adults", 1)) + int(p.get("children", 0))) if isinstance(p, dict) else max(1, int(p))
    )


def _price(snap: dict) -> tuple[int | None, int | None]:
    p = snap.get("price") or {}
    return p.get("min_minor"), p.get("max_minor")


def leg_row(journey: Journey, seq: int, snap: dict, kind: str) -> JourneyLeg:
    lo, hi = _price(snap)
    mode = booking_mode_for(snap, journey.is_demo)
    if mode == "SIMULATED" and not journey.is_demo:  # belt and braces; the DB check enforces this too
        raise ValidationFailed("Simulated booking is only possible in Demo Mode.")
    return JourneyLeg(
        id=uuid.uuid4(),
        journey_id=journey.id,
        is_demo=journey.is_demo,
        seq=seq,
        kind=kind,
        mode=snap["mode"],
        offer_provider_id=snap["offer_provider_id"],
        offer_snapshot=snap,
        from_location_id=snap.get("from_loc") if kind == "transport" else None,
        to_location_id=snap.get("to_loc") if kind == "transport" else None,
        depart_at=_dt(snap.get("depart_at")),
        arrive_at=_dt(snap.get("arrive_at")),
        price_min_minor=lo,
        price_max_minor=hi,
        provenance=snap.get("provenance") or {},
        booking_mode=mode,
        handoff_url=snap.get("handoff_url"),
        status=str(S.NOT_STARTED),
        is_active=True,
        version=0,
        created_at=clock.now(),
    )


async def create(db: AsyncSession, sess: AppSession, option_id: uuid.UUID, hotel: dict | None) -> Journey:
    found = await search_service.get_option(db, sess, option_id)
    opt, run, ss = found
    raw = sorted(opt.legs, key=lambda x: x["seq"])
    if not raw:
        raise ValidationFailed("This option has no legs.")
    req = ss.requirements or {}
    first, last = raw[0]["leg"], raw[-1]["leg"]
    now = clock.now()
    j = Journey(
        id=uuid.uuid4(),
        session_id=sess.id,
        source_option_id=opt.id,
        parent_journey_id=ss.outbound_journey_id,
        is_demo=ss.is_demo,
        title=f"{first.get('from_city')} → {last.get('to_city')}",
        origin_id=req.get("origin_id") or first.get("from_city"),
        destination_id=req.get("destination_id") or last.get("to_city"),
        start_at=_dt(first.get("depart_at")),
        end_at=_dt(last.get("arrive_at")),
        passengers=_pax(req),
        status="NOT_STARTED",
        version=0,
        created_at=now,
        updated_at=now,
    )
    db.add(j)
    await db.flush()
    rows = [leg_row(j, x["seq"], x["leg"], "transport") for x in raw]
    hotel_row = None
    if hotel:
        ci = date.fromisoformat(str(hotel.get("check_in") or (j.end_at.date() if j.end_at else None)))
        co = date.fromisoformat(str(hotel["check_out"])) if hotel.get("check_out") else None
        if co is None:
            nights = int(hotel.get("nights") or 1)
            from datetime import timedelta

            co = ci + timedelta(days=nights)
        snap = await hotel_snapshot(hotel, ci, co, j.is_demo)
        hotel_row = leg_row(j, len(rows) + 1, snap, "stay")
        rows.append(hotel_row)
        j.end_at = _dt(snap["arrive_at"])
    for r in rows:
        db.add(r)
    await db.flush()
    transfers = [int((x.get("transfer_after") or {}).get("transfer_min") or 0) for x in raw[:-1]]
    transport = [LegOption.model_validate(x["leg"]) for x in raw]
    for d in deps_mod.build(transport, transfers, hotel_row.seq if hotel_row else None):
        up, down = rows[d.upstream_seq - 1], rows[d.downstream_seq - 1]
        db.add(
            LegDependency(
                upstream_leg_id=up.id,
                downstream_leg_id=down.id,
                kind=d.kind,
                hub_location_id=up.to_location_id,
                min_buffer_min=d.min_buffer_min,
            )
        )
    await brepo.add_event(
        db,
        j.id,
        "JOURNEY_CREATED",
        "user",
        payload={"option_id": str(opt.id), "is_demo": j.is_demo, "legs": len(rows)},
    )
    await db.commit()
    return j


async def hotel_snapshot(hotel: dict, ci: date, co: date, is_demo: bool) -> dict:
    from app.services import hotel_service

    return await hotel_service.stay_snapshot(hotel["hotel_id"], hotel.get("room_offer_ref"), ci, co, is_demo)


async def owned(db: AsyncSession, sess: AppSession, journey_id: uuid.UUID) -> Journey:
    j = await jrepo.get_owned(db, journey_id, sess.id)
    if j is None:
        raise NotFound("Journey not found.")
    return j


def booking_out(b: Booking | None) -> dict | None:
    if b is None:
        return None
    return {
        "id": b.id,
        "attempt_no": b.attempt_no,
        "status": b.status,
        "executor_provider_id": b.executor_provider_id,
        "confirmation_source": b.confirmation_source,
        "supplier_ref": b.supplier_ref,
        "amount_minor": b.amount_minor,
        "price_basis": b.price_basis or {},
        "confirmed_at": b.confirmed_at,
        "cancelled_at": b.cancelled_at,
        "is_demo_booking": b.confirmation_source == "SIMULATED",
    }


def leg_actions(leg: JourneyLeg, saga_busy: bool) -> list[str]:
    acts = list(ACTIONS.get(S(leg.status), []))
    if saga_busy and "book" in acts:
        acts.remove("book")
    if leg.status == S.CANCELLING and leg.booking_mode == "HANDOFF":
        acts = ["handoff_open", "handoff_confirm"]
    return acts


async def read_model(db: AsyncSession, j: Journey) -> dict[str, Any]:
    legs = await jrepo.legs(db, j.id)
    active = [x for x in legs if x.is_active]
    bookings = {b.id: b for b in await jrepo.bookings_for_legs(db, [x.id for x in legs])}
    deps = await jrepo.dependencies(db, [x.id for x in active])
    saga = await saga_repo.active_saga(db, j.id)
    case = await jrepo.open_case(db, j.id)
    pend = await jrepo.pending_approvals(db, j.id)
    by_id = {x.id: x for x in legs}
    saga_busy = saga is not None and saga.status == "RUNNING"
    travellers = await jrepo.travellers(db, j.id)

    def margin(d: LegDependency) -> int | None:
        u, w = by_id.get(d.upstream_leg_id), by_id.get(d.downstream_leg_id)
        if not u or not w or not u.arrive_at or not w.depart_at:
            return None
        return int((w.depart_at - u.arrive_at).total_seconds() // 60) - d.min_buffer_min

    return {
        "id": j.id,
        "is_demo": j.is_demo,
        "title": j.title,
        "status": j.status,
        "version": j.version,
        "origin_id": j.origin_id,
        "destination_id": j.destination_id,
        "start_at": j.start_at,
        "end_at": j.end_at,
        "passengers": j.passengers,
        "parent_journey_id": j.parent_journey_id,
        "source_option_id": j.source_option_id,
        "created_at": j.created_at,
        "travellers_complete": len(travellers) >= j.passengers,
        "travellers": [
            {"idx": t.idx, "traveller_type": t.traveller_type, "has_name": bool(t.full_name)}
            for t in travellers
        ],
        "legs": [
            {
                "id": x.id,
                "seq": x.seq,
                "kind": x.kind,
                "mode": x.mode,
                "status": x.status,
                "booking_mode": x.booking_mode,
                "offer_provider_id": x.offer_provider_id,
                "service_name": (x.offer_snapshot or {}).get("service_name"),
                "from_location_id": x.from_location_id,
                "to_location_id": x.to_location_id,
                "from_city": (x.offer_snapshot or {}).get("from_city"),
                "to_city": (x.offer_snapshot or {}).get("to_city"),
                "depart_at": x.depart_at,
                "arrive_at": x.arrive_at,
                "price_min_minor": x.price_min_minor,
                "price_max_minor": x.price_max_minor,
                "provenance": x.provenance or {},
                "handoff_url": x.handoff_url,
                "handoff": handoff_card(x.offer_snapshot or {}) if x.booking_mode == "HANDOFF" else None,
                "is_active": x.is_active,
                "replaced_by_leg_id": x.replaced_by_leg_id,
                "is_simulated": bool((x.offer_snapshot or {}).get("is_simulated")),
                "property": (x.offer_snapshot or {}).get("property"),
                "room": (x.offer_snapshot or {}).get("room"),
                "active_booking": booking_out(bookings.get(x.active_booking_id))
                if x.active_booking_id
                else None,
                "actions": leg_actions(x, saga_busy) if x.is_active else [],
                "version": x.version,
            }
            for x in legs
        ],
        "dependencies": [
            {
                "upstream": d.upstream_leg_id,
                "downstream": d.downstream_leg_id,
                "kind": d.kind,
                "min_buffer_min": d.min_buffer_min,
                "margin_min": margin(d),
            }
            for d in deps
        ],
        "active_saga": {"id": saga.id, "kind": saga.kind, "status": saga.status} if saga else None,
        "open_recovery_case_id": case.id if case else None,
        "pending_approvals": [{"id": a.id, "kind": a.kind, "expires_at": a.expires_at} for a in pend],
        "can_book_all": any(x.is_active and x.status == S.NOT_STARTED for x in legs) and not saga_busy,
    }


async def get(db: AsyncSession, sess: AppSession, journey_id: uuid.UUID) -> dict:
    j = await owned(db, sess, journey_id)
    await due.process_due(db, j)
    return await read_model(db, j)


async def list_mine(db: AsyncSession, sess: AppSession) -> list[dict]:
    out = []
    for j in await jrepo.list_owned(db, sess.id):
        out.append(
            {
                "id": j.id,
                "title": j.title,
                "status": j.status,
                "is_demo": j.is_demo,
                "start_at": j.start_at,
                "end_at": j.end_at,
                "passengers": j.passengers,
                "parent_journey_id": j.parent_journey_id,
                "created_at": j.created_at,
            }
        )
    return out


async def put_travellers(
    db: AsyncSession, sess: AppSession, journey_id: uuid.UUID, items: list[dict]
) -> dict:
    """Traveller PII stays in this table only; never logged, never in events, never sent to an LLM (§8)."""
    j = await owned(db, sess, journey_id)
    if len(items) != j.passengers:
        raise ValidationFailed(f"Enter details for exactly {j.passengers} traveller(s).")
    rows = []
    for i, t in enumerate(items):
        name = (t.get("full_name") or "").strip()
        if not name or len(name) > 120:
            raise ValidationFailed(
                "Each traveller needs a full name (up to 120 characters).", details={"index": i}
            )
        rows.append(
            JourneyTraveller(
                id=uuid.uuid4(),
                journey_id=j.id,
                idx=i,
                full_name=name,
                age=t.get("age"),
                traveller_type=t.get("traveller_type") or "adult",
            )
        )
    await jrepo.replace_travellers(db, j.id, rows)
    await brepo.add_event(
        db, j.id, "TRAVELLERS_SAVED", "user", payload={"count": len(rows)}
    )  # count only, no PII
    await db.commit()
    return await read_model(db, j)


async def plan_return(db: AsyncSession, sess: AppSession, journey_id: uuid.UUID) -> uuid.UUID:
    """Return search session linked to this journey; is_demo inherited (§4.9)."""
    from app.db_models import SearchSession

    j = await owned(db, sess, journey_id)
    src = None
    if j.source_option_id:
        found = await srepo.get_option_owned(db, j.source_option_id, sess.id)
        src = found[2] if found else None
    req = dict((src.requirements if src else {}) or {})
    req.update(
        {
            "origin_id": j.destination_id,
            "destination_id": j.origin_id,
            "depart_date": None,
            "return_date": None,
            "arrive_by": None,
        }
    )
    if src and (src.requirements or {}).get("return_date"):
        req["depart_date"] = src.requirements["return_date"]
    now = clock.now()
    ss = SearchSession(
        id=uuid.uuid4(),
        session_id=sess.id,
        is_demo=j.is_demo,
        trip_direction="return",
        outbound_journey_id=j.id,
        status="collecting",
        requirements=req,
        requirements_version=0,
        created_at=now,
        updated_at=now,
    )
    db.add(ss)
    await db.commit()
    return ss.id
