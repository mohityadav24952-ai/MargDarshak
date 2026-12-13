"""Running days, day offsets, D-1/D-2 departures (§4.14). Pure functions over stop rows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
MAX_DAY_OFFSET = 2  # trains that left their origin on D-1 or D-2 and reach the boarding station on D


@dataclass(frozen=True)
class StopRow:
    train_number: str
    train_name: str
    train_type: str | None
    classes: tuple[str, ...]
    running_days: int | None  # bitmask Mon=1..Sun=64 at origin; None = unknown
    timetable_year: int | None
    seq: int
    station_id: str
    arrival_time: time | None
    departure_time: time | None
    day_offset: int
    distance_km: int | None = None


@dataclass(frozen=True)
class Trip:
    train_number: str
    train_name: str
    train_type: str | None
    classes: tuple[str, ...]
    board: StopRow
    alight: StopRow
    origin_date: date
    depart_at: datetime
    arrive_at: datetime
    running_days_verified: bool
    timetable_year: int | None

    @property
    def duration_min(self) -> int:
        return int((self.arrive_at - self.depart_at).total_seconds() // 60)


def weekday_bit(d: date) -> int:
    return 1 << d.weekday()  # Mon=1 .. Sun=64


def runs_on(running_days: int | None, origin_date: date) -> bool | None:
    """True/False when known; None when the dataset has no running days (shown 'not verified')."""
    if running_days is None:
        return None
    return bool(running_days & weekday_bit(origin_date))


def origin_date_for(travel_date: date, day_offset: int) -> date:
    """Running days apply at the train's origin: origin date = travel date − day_offset(boarding)."""
    return travel_date - timedelta(days=day_offset)


def at(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=IST)


def trips_on(
    stops_by_train: dict[str, list[StopRow]],
    boarding_ids: set[str],
    alighting_ids: set[str],
    travel_date: date,
) -> list[Trip]:
    """All trips boarding at any of boarding_ids on travel_date (local) and alighting later at alighting_ids."""
    trips: list[Trip] = []
    for stops in stops_by_train.values():
        stops = sorted(stops, key=lambda s: s.seq)
        for i, b in enumerate(stops):
            if b.station_id not in boarding_ids or b.departure_time is None or b.day_offset > MAX_DAY_OFFSET:
                continue
            od = origin_date_for(travel_date, b.day_offset)
            running = runs_on(b.running_days, od)
            if running is False:
                continue
            for a in stops[i + 1 :]:
                if a.station_id not in alighting_ids or a.arrival_time is None:
                    continue
                dep = at(od + timedelta(days=b.day_offset), b.departure_time)
                arr = at(od + timedelta(days=a.day_offset), a.arrival_time)
                if arr <= dep:
                    continue
                trips.append(
                    Trip(
                        b.train_number,
                        b.train_name,
                        b.train_type,
                        b.classes,
                        b,
                        a,
                        od,
                        dep,
                        arr,
                        running is True,
                        b.timetable_year,
                    )
                )
                break  # first matching alighting stop for this boarding stop
    # one trip per train: earliest boarding stop that reaches a destination stop
    best: dict[str, Trip] = {}
    for t in trips:
        cur = best.get(t.train_number)
        if cur is None or t.duration_min < cur.duration_min:
            best[t.train_number] = t
    return sorted(best.values(), key=lambda t: t.depart_at)
