"""§13.3 timetable: running days at origin vs mid-route boarding; D-1/D-2 departures; unknown days."""

from datetime import date, time

from app.route_engine.timetable import StopRow, runs_on, trips_on


def stops(running_days=None):
    common = dict(
        train_number="12628",
        train_name="Karnataka Exp",
        train_type="SF",
        classes=("SL", "3A"),
        running_days=running_days,
        timetable_year=2016,
    )
    return {
        "12628": [
            StopRow(
                seq=1,
                station_id="stn:NDLS",
                arrival_time=None,
                departure_time=time(21, 15),
                day_offset=0,
                **common,
            ),
            StopRow(
                seq=2,
                station_id="stn:BPL",
                arrival_time=time(7, 30),
                departure_time=time(7, 40),
                day_offset=1,
                **common,
            ),
            StopRow(
                seq=3,
                station_id="stn:SBC",
                arrival_time=time(13, 40),
                departure_time=None,
                day_offset=2,
                **common,
            ),
        ]
    }


def test_running_days_checked_at_origin_for_mid_route_boarding():
    fri = date(2027, 1, 15)  # Friday
    thu_bit = 1 << 3  # Thursday at origin
    trips = trips_on(stops(thu_bit), {"stn:BPL"}, {"stn:SBC"}, fri)
    assert len(trips) == 1 and trips[0].origin_date == date(2027, 1, 14)
    assert trips[0].running_days_verified is True
    assert (
        trips_on(stops(1 << 4), {"stn:BPL"}, {"stn:SBC"}, fri) == []
    )  # left origin Friday → boards Saturday


def test_day_offsets_for_arrival():
    trips = trips_on(stops(), {"stn:NDLS"}, {"stn:SBC"}, date(2027, 1, 15))
    t = trips[0]
    assert t.depart_at.day == 15 and t.arrive_at.day == 17 and t.arrive_at.hour == 13


def test_d_minus_2_departure_reaching_boarding_on_d():
    trips = trips_on(stops(), {"stn:SBC"}, {"stn:XYZ"}, date(2027, 1, 17))
    assert trips == []  # SBC is the last stop: nothing departs from it
    trips = trips_on(stops(), {"stn:BPL"}, {"stn:SBC"}, date(2027, 1, 16))
    assert trips[0].origin_date == date(2027, 1, 15)


def test_unknown_running_days_lower_confidence():
    assert runs_on(None, date(2027, 1, 15)) is None
    t = trips_on(stops(None), {"stn:NDLS"}, {"stn:BPL"}, date(2027, 1, 15))[0]
    assert t.running_days_verified is False
    from app.domain.provenance import leg_confidence
    from tests.factories import dt, train

    leg = train("a", "b", dt(6))
    assert leg_confidence(leg, dt(0)) == 0.4
