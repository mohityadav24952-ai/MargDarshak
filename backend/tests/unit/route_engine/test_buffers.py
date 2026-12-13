"""§13.3 route feasibility: buffer table for every mode pair incl. the timetable +60 rule."""

from app.domain.enums import RiskLevel
from app.route_engine.buffers import required_buffer, risk_for_margin
from tests.factories import dt, flight, road, simbus, train


def test_train_to_train_same_station_and_long_inbound():
    a = train("a", "b", dt(6), dur=300)
    b = train("b", "c", dt(13), number="2")
    assert required_buffer(a, b, 40, same_point=True) == 45
    long = train("a", "b", dt(6), dur=13 * 60)
    assert required_buffer(long, b, 0, same_point=True) == 90


def test_train_to_train_different_station():
    assert required_buffer(train("a", "b", dt(6)), train("b", "c", dt(13), number="2"), 40) == 100


def test_bus_to_train_and_flight():
    bus = simbus("a", "b", dt(6))
    assert required_buffer(bus, train("b", "c", dt(13)), 30) == 120
    assert required_buffer(bus, flight("b", "c", dt(18)), 60) == 120 + 60 + 60
    assert required_buffer(road("a", "b"), flight("b", "c", dt(18)), 60) == 240


def test_train_to_flight_with_timetable_snapshot_extra():
    # Datameet snapshot train → flight: 120 + transfer + 30 + 60
    assert required_buffer(train("a", "b", dt(6)), flight("b", "c", dt(18)), 50) == 120 + 50 + 30 + 60


def test_flight_to_any_and_checked_bags():
    f = flight("a", "b", dt(6))
    assert required_buffer(f, train("b", "c", dt(13)), 40) == 85
    fb = flight("a", "b", dt(6), checked_bags=True)
    assert required_buffer(fb, simbus("b", "c", dt(13)), 40) == 100
    assert required_buffer(f, flight("b", "c", dt(13)), 0, same_point=True) == 45 + 120


def test_other_pairs_d008():
    assert required_buffer(train("a", "b", dt(6)), simbus("b", "c", dt(13)), 20) == 50
    assert required_buffer(simbus("a", "b", dt(6)), simbus("b", "c", dt(13)), 20) == 80


def test_risk_levels():
    assert risk_for_margin(60) == RiskLevel.SAFE
    assert risk_for_margin(0) == RiskLevel.TIGHT
    assert risk_for_margin(59) == RiskLevel.TIGHT
    assert risk_for_margin(-1) is None
