"""Shared flight normalization helpers."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import Attr, FlightAttributes, LegOption, LegQuery, ProvenanceSet, ProvenanceTag
from app.domain.money import PriceRange

IST = ZoneInfo("Asia/Kolkata")


def red_eye(dep: datetime) -> bool:
    h = dep.astimezone(IST).hour
    return h >= 23 or h < 5


def flight_option(
    *,
    provider: str,
    q: LegQuery,
    from_code: str,
    to_code: str,
    dep: datetime,
    arr: datetime,
    duration: int,
    airline: str,
    flight_numbers: list[str],
    price_minor: int | None,
    label: Provenance,
    fetched_at: datetime | None,
    handoff_url: str | None,
    extra_ref: str = "",
    fare_family: str | None = None,
    checked_bags: int | None = None,
    note: str | None = None,
    offer_id: str | None = None,
) -> LegOption:
    sid = "+".join(flight_numbers) or airline
    tag = ProvenanceTag(label=label, source=provider, fetched_at=fetched_at, note=note)
    ps = ProvenanceSet(
        schedule=tag,
        price=tag
        if price_minor is not None
        else ProvenanceTag(
            label=Provenance.UNAVAILABLE, source=provider, note="price not provided by source"
        ),
        availability=ProvenanceTag(
            label=Provenance.UNAVAILABLE, source=provider, note="seat availability not provided by source"
        ),
        booking=ProvenanceTag(label=Provenance.HANDOFF, source=provider),
    )
    attrs = FlightAttributes(
        airline=airline,
        flight_numbers=flight_numbers,
        stops=max(len(flight_numbers) - 1, 0),
        fare_family=Attr[str](value=fare_family, provenance=label) if fare_family else Attr[str].unknown(),
        checked_bag_kg=Attr[int].unknown(),
        cabin_bag_kg=Attr[int].unknown(),
        refundable=Attr[bool].unknown(),
    )
    return LegOption(
        option_ref=LegOption.make_ref(provider, sid, dep, extra_ref),
        mode=Mode.FLIGHT,
        offer_provider_id=provider,
        service_name=f"{airline} {' / '.join(flight_numbers)}".strip(),
        from_loc=f"apt:{from_code}",
        to_loc=f"apt:{to_code}",
        from_city=q.origin.city,
        to_city=q.destination.city,
        depart_at=dep,
        arrive_at=arr,
        duration_min=duration,
        price=PriceRange.exact(price_minor) if price_minor is not None else None,
        attributes=attrs,
        provenance=ps,
        booking_mode=BookingMode.HANDOFF,
        handoff_url=handoff_url,
        is_simulated=False,
        overnight=red_eye(dep),
        checked_bags=bool(checked_bags),
        service_id=sid,
        offer_id=offer_id,
    )


def spread_pick(options: list[LegOption], cap: int = 15) -> list[LegOption]:
    """Cheapest + fastest + spread across the day (§4.5 step 3)."""
    if len(options) <= cap:
        return sorted(options, key=lambda o: o.depart_at)
    chosen: dict[str, LegOption] = {}
    by_price = sorted(options, key=lambda o: (o.price.min_minor if o.price else 10**12, o.depart_at))
    for o in by_price[:5]:
        chosen[o.option_ref] = o
    for o in sorted(options, key=lambda o: (o.duration_min, o.depart_at))[:4]:
        chosen[o.option_ref] = o
    buckets: dict[int, LegOption] = {}
    for o in by_price:
        b = o.depart_at.astimezone(IST).hour // 3
        buckets.setdefault(b, o)
    for o in buckets.values():
        if len(chosen) >= cap:
            break
        chosen[o.option_ref] = o
    return sorted(chosen.values(), key=lambda o: o.depart_at)[:cap]
