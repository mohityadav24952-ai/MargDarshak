"""Builders for domain objects in unit tests."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import (
    Attr,
    BusAttributes,
    FlightAttributes,
    LegOption,
    Passengers,
    ProvenanceSet,
    ProvenanceTag,
    TrainAttributes,
    TripRequirements,
)
from app.domain.money import PriceRange, rupees
from app.domain.provenance import DATAMEET_SOURCE
from app.route_engine.combine import JoinContext
from app.route_engine.timetable import IST

D = date(2027, 1, 15)
SUFFIX = {Mode.FLIGHT: "apt", Mode.TRAIN: "stn", Mode.BUS: "bus", Mode.HOTEL: "htl", Mode.CAB: "cab"}


def dt(h: int, m: int = 0, day: int = 0) -> datetime:
    return datetime.combine(D + timedelta(days=day), time(h, m), tzinfo=IST)


def prov(label: Provenance, source: str = "test", fetched_at: datetime | None = None) -> ProvenanceSet:
    return ProvenanceSet.uniform(label, source, fetched_at=fetched_at)


def leg(
    mode: Mode,
    frm: str,
    to: str,
    dep: datetime | None,
    dur: int,
    price_rs: float | None = 1000,
    provider: str = "test",
    label: Provenance = Provenance.CACHED,
    sid: str = "",
    sim: bool = False,
    attributes=None,
    price_range: PriceRange | None = None,
    checked_bags: bool = False,
    from_loc: str | None = None,
    to_loc: str | None = None,
    source: str | None = None,
) -> LegOption:
    sid = sid or f"{mode}-{frm}-{to}-{dep.isoformat() if dep else 'flex'}"
    p = price_range or (PriceRange.exact(rupees(price_rs)) if price_rs is not None else None)
    ps = prov(label, source or provider)
    if label == Provenance.STATIC and (source or provider) == DATAMEET_SOURCE:
        ps = ProvenanceSet(
            schedule=ProvenanceTag(label=Provenance.STATIC, source=DATAMEET_SOURCE),
            price=ProvenanceTag(label=Provenance.ESTIMATED, source="fares"),
            availability=ProvenanceTag(label=Provenance.UNAVAILABLE, source=DATAMEET_SOURCE),
            booking=ProvenanceTag(label=Provenance.HANDOFF, source="irctc"),
        )
    return LegOption(
        option_ref=LegOption.make_ref(provider, sid, dep),
        mode=mode,
        offer_provider_id=provider,
        service_name=sid,
        from_loc=from_loc or f"{frm}-{SUFFIX[mode]}",
        to_loc=to_loc or f"{to}-{SUFFIX[mode]}",
        from_city=frm,
        to_city=to,
        depart_at=dep,
        arrive_at=(dep + timedelta(minutes=dur)) if dep else None,
        duration_min=dur,
        price=p,
        provenance=ps,
        booking_mode=BookingMode.SIMULATED if sim else BookingMode.HANDOFF,
        is_simulated=sim,
        attributes=attributes,
        service_id=sid,
        checked_bags=checked_bags,
    )


def flight(frm, to, dep, dur=160, price=5000, **kw):
    return leg(
        Mode.FLIGHT,
        frm,
        to,
        dep,
        dur,
        price,
        provider=kw.pop("provider", "ignav"),
        attributes=FlightAttributes(airline="TestAir", flight_numbers=["TA1"]),
        **kw,
    )


def train(frm, to, dep, dur=300, price=None, year=2016, number="12018", classes=("CC",), **kw):
    return leg(
        Mode.TRAIN,
        frm,
        to,
        dep,
        dur,
        price,
        provider="datameet_trains",
        label=Provenance.STATIC,
        source=DATAMEET_SOURCE,
        sid=number,
        attributes=TrainAttributes(
            train_number=number,
            classes_available=list(classes),
            running_days_verified=False,
            timetable_year=year,
        ),
        price_range=PriceRange(min_minor=rupees(800), max_minor=rupees(1000)),
        **kw,
    )


def road(frm, to, dur=360, **kw):
    return leg(
        Mode.BUS,
        frm,
        to,
        None,
        dur,
        None,
        provider="road_estimate",
        label=Provenance.ESTIMATED,
        price_range=PriceRange(min_minor=rupees(300), max_minor=rupees(600)),
        **kw,
    )


def simbus(frm, to, dep, dur=360, price=900, **kw):
    attrs = kw.pop("attributes", None) or BusAttributes(
        ac=Attr(value=True, provenance=Provenance.SIMULATED),
        seat_types=Attr(value=["sleeper"], provenance=Provenance.SIMULATED),
    )
    return leg(
        Mode.BUS,
        frm,
        to,
        dep,
        dur,
        price,
        provider="sim_bus",
        label=Provenance.SIMULATED,
        sim=True,
        attributes=attrs,
        **kw,
    )


def requirements(**kw) -> TripRequirements:
    base = dict(origin_id="city:a", destination_id="city:d", depart_date=D, passengers=Passengers(adults=1))
    base.update(kw)
    return TripRequirements(**base)


def ctx(req: TripRequirements | None = None, transfer: int = 30, egress: int = 0) -> JoinContext:
    return JoinContext(
        req=req or requirements(),
        depart_date=D,
        transfer=lambda a, b: (transfer, Provenance.ESTIMATED),
        egress=lambda loc: egress,
    )
