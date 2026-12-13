"""Datameet timetable snapshot (§5.2, §4.10, §4.14): local tables only, no network calls, IRCTC handoff.

schedule STATIC ("Timetable snapshot (<year>)"), price ESTIMATED (distance-slab range), availability
UNAVAILABLE, booking HANDOFF. Distance: per-stop distance_km when both stops have it, else great-circle
× 1.25 rail factor (D-009).
"""

from __future__ import annotations

from typing import Protocol

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import (
    FareClass,
    LegOption,
    LegQuery,
    ProvenanceSet,
    ProvenanceTag,
    TrainAttributes,
)
from app.domain.provenance import DATAMEET_SOURCE
from app.providers.base import Capability, ProviderAdapter, SearchResult
from app.route_engine import fares
from app.route_engine.geo import haversine_km
from app.route_engine.timetable import IST, StopRow, Trip, trips_on

IRCTC_URL = "https://www.irctc.co.in/nget/train-search"
RAIL_FACTOR = 1.25
MAX_TRAINS = 15


class TimetableStore(Protocol):
    async def stops(
        self, boarding_ids: set[str], alighting_ids: set[str]
    ) -> tuple[dict[str, list[StopRow]], dict[str, tuple[float, float]]]:
        """(stop rows of every train calling at a boarding id and later at an alighting id, station coords)."""
        ...


class MemoryTimetable:
    def __init__(self, stops: dict[str, list[StopRow]], coords: dict[str, tuple[float, float]]):
        self._stops, self._coords = stops, coords

    async def stops(self, boarding_ids, alighting_ids):
        return self._stops, self._coords


class DbTimetable:
    SQL = """
        SELECT ts.train_number, t.name, t.train_type, t.classes, t.running_days, t.timetable_year,
               ts.seq, ts.station_id, ts.arrival_time, ts.departure_time, ts.day_offset, ts.distance_km
        FROM train_stops ts JOIN trains t ON t.number = ts.train_number
        WHERE ts.train_number IN (
            SELECT a.train_number FROM train_stops a
            JOIN train_stops b ON b.train_number = a.train_number AND b.seq > a.seq
            WHERE a.station_id = ANY(:o) AND b.station_id = ANY(:d))
        ORDER BY ts.train_number, ts.seq
    """

    async def stops(self, boarding_ids, alighting_ids):
        from sqlalchemy import text

        from app.db import session_scope

        out: dict[str, list[StopRow]] = {}
        async with session_scope() as db:
            rows = await db.execute(text(self.SQL), {"o": list(boarding_ids), "d": list(alighting_ids)})
            for r in rows:
                out.setdefault(r.train_number, []).append(
                    StopRow(
                        r.train_number,
                        r.name,
                        r.train_type,
                        tuple(r.classes or ()),
                        r.running_days,
                        r.timetable_year,
                        r.seq,
                        r.station_id,
                        r.arrival_time,
                        r.departure_time,
                        r.day_offset,
                        r.distance_km,
                    )
                )
            ids = list(boarding_ids | alighting_ids)
            coords = {
                r.id: (r.lat, r.lon)
                for r in await db.execute(
                    text("SELECT id, lat, lon FROM locations WHERE id = ANY(:ids) AND lat IS NOT NULL"),
                    {"ids": ids},
                )
            }
        return out, coords


def trip_distance_km(trip: Trip, coords: dict[str, tuple[float, float]]) -> float | None:
    b, a = trip.board, trip.alight
    if b.distance_km is not None and a.distance_km is not None and a.distance_km > b.distance_km:
        return float(a.distance_km - b.distance_km)
    if b.station_id in coords and a.station_id in coords:
        return haversine_km(*coords[b.station_id], *coords[a.station_id]) * RAIL_FACTOR
    return None


def to_option(trip: Trip, q: LegQuery, coords: dict[str, tuple[float, float]]) -> LegOption:
    km = trip_distance_km(trip, coords)
    year = trip.timetable_year
    sched = ProvenanceTag(
        label=Provenance.STATIC,
        source=DATAMEET_SOURCE,
        note=f"Timetable snapshot ({year})" if year else "Timetable snapshot",
    )
    classes = [
        FareClass(code=c, price=fares.train_class_fare(c, km), provenance=Provenance.ESTIMATED)
        if km
        else FareClass(code=c)
        for c in sorted(
            trip.classes, key=lambda c: fares.CLASS_ORDER.index(c) if c in fares.CLASS_ORDER else 99
        )
    ]
    price = fares.cheapest_train_fare(list(trip.classes), km) if km else None
    ps = ProvenanceSet(
        schedule=sched,
        price=ProvenanceTag(label=Provenance.ESTIMATED, source="fares", note="distance-slab estimate ±15%")
        if price
        else ProvenanceTag(label=Provenance.UNAVAILABLE, source="fares", note="distance unknown"),
        availability=ProvenanceTag(
            label=Provenance.UNAVAILABLE, source=DATAMEET_SOURCE, note="check availability on IRCTC"
        ),
        booking=ProvenanceTag(label=Provenance.HANDOFF, source="irctc"),
    )
    dep, arr = trip.depart_at, trip.arrive_at
    return LegOption(
        option_ref=LegOption.make_ref("datameet_trains", trip.train_number, dep),
        mode=Mode.TRAIN,
        offer_provider_id="datameet_trains",
        service_name=f"{trip.train_number} {trip.train_name}",
        from_loc=trip.board.station_id,
        to_loc=trip.alight.station_id,
        from_city=q.origin.city,
        to_city=q.destination.city,
        depart_at=dep,
        arrive_at=arr,
        duration_min=trip.duration_min,
        price=price,
        classes=classes,
        attributes=TrainAttributes(
            train_number=trip.train_number,
            train_type=trip.train_type,
            classes_available=[c.code for c in classes],
            running_days_verified=trip.running_days_verified,
            timetable_year=year,
        ),
        provenance=ps,
        booking_mode=BookingMode.HANDOFF,
        handoff_url=IRCTC_URL,
        overnight=dep.astimezone(IST).date() != arr.astimezone(IST).date() or dep.astimezone(IST).hour >= 21,
        distance_km=round(km, 1) if km else None,
        service_id=trip.train_number,
    )


class DatameetTrainsAdapter(ProviderAdapter):
    id = "datameet_trains"
    mode = Mode.TRAIN
    display_name = "Indian Railways timetable (Datameet snapshot)"
    capabilities = Capability.SEARCH | Capability.HANDOFF
    default_provenance = Provenance.STATIC
    attribution = "Datameet railways dataset (CC0)"

    def __init__(self, store: TimetableStore):
        self.store = store

    async def search(self, q: LegQuery) -> SearchResult:
        board = {p for p in q.origin_points if p.startswith("stn:")}
        alight = {p for p in q.destination_points if p.startswith("stn:")}
        if not board or not alight:
            return SearchResult(provenance=Provenance.UNAVAILABLE, note="no railway station for this city")
        stops, coords = await self.store.stops(board, alight)
        trips = trips_on(stops, board, alight, q.date)
        if q.earliest_departure:
            trips = [t for t in trips if t.depart_at >= q.earliest_departure]
        opts = [to_option(t, q, coords) for t in trips[: MAX_TRAINS * 2]]
        opts = sorted(opts, key=lambda o: o.depart_at)[:MAX_TRAINS]
        if not opts:
            return SearchResult(
                provenance=Provenance.UNAVAILABLE, note="no direct train in the timetable snapshot"
            )
        return SearchResult(
            real_options=opts,
            provenance=Provenance.STATIC,
            handoff_links=[{"title": "Check availability on IRCTC", "url": IRCTC_URL}],
        )

    def handoff_url(self, option: LegOption) -> str | None:
        return IRCTC_URL
