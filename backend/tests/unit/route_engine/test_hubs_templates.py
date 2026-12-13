"""§13.3: T2 finds Dehradun→Haridwar→Delhi→Bengaluru; 150 km flight threshold; mode eligibility."""

import pytest

from app.domain.enums import Mode
from app.route_engine.hubs import CityNode, select
from app.route_engine.templates import build, eligible_modes, unique_segments
from tests.helpers import reference_rows


@pytest.fixture(scope="module")
def cities():
    return {
        r["id"]: CityNode(
            r["id"], r["name"], r["lat"], r["lon"], r["hub_rank"], r["has_airport"], r["has_major_station"]
        )
        for r in reference_rows()
        if r["kind"] == "city"
    }


ALL = {Mode.FLIGHT, Mode.TRAIN, Mode.BUS}


def test_delhi_is_top_hub_dehradun_bengaluru(cities):
    hubs = select(cities["city:dehradun"], cities["city:bengaluru"], list(cities.values()))
    assert hubs[0].id == "city:delhi" and len(hubs) <= 4


def test_t2_finds_haridwar_delhi(cities):
    ts = build(cities["city:dehradun"], cities["city:bengaluru"], list(cities.values()), ALL)
    names = [t.name for t in ts]
    assert "T0" in names and "T1:city:delhi" in names
    assert "T2:city:haridwar:city:delhi" in names
    t2 = next(t for t in ts if t.name == "T2:city:haridwar:city:delhi")
    assert Mode.BUS in t2.segments[0].modes and Mode.TRAIN in t2.segments[1].modes
    assert Mode.FLIGHT in t2.segments[2].modes


def test_flight_threshold_150km(cities):
    # Dehradun–Delhi ≈ 200 km straight line: flights considered
    assert Mode.FLIGHT in eligible_modes(cities["city:dehradun"], cities["city:delhi"], ALL)
    # Mumbai–Pune ≈ 120 km: no flights
    assert Mode.FLIGHT not in eligible_modes(cities["city:mumbai"], cities["city:pune"], ALL)


def test_bus_limit_and_user_modes_only_remove(cities):
    assert Mode.BUS not in eligible_modes(cities["city:delhi"], cities["city:bengaluru"], ALL)
    assert eligible_modes(cities["city:dehradun"], cities["city:delhi"], {Mode.TRAIN}) == (Mode.TRAIN,)
    # Bilaspur (HP) has no station or airport: user asking for trains adds nothing
    assert eligible_modes(cities["city:bilaspur-hp"], cities["city:chandigarh"], {Mode.TRAIN}) == ()


def test_segment_budget(cities):
    ts = build(cities["city:dehradun"], cities["city:bengaluru"], list(cities.values()), ALL)
    assert len(unique_segments(ts)) <= 40
