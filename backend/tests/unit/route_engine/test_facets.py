"""§13.3 bus facets."""

from app.domain.enums import Provenance
from app.domain.models import Attr, BusAttributes
from app.route_engine import facets
from tests.factories import dt, road, simbus

S = Provenance.SIMULATED


def bus(ac, seats, make="volvo", berths=None, op="op_a"):
    return simbus(
        "a",
        "b",
        dt(9),
        attributes=BusAttributes(
            ac=Attr(value=ac, provenance=S),
            seat_types=Attr(value=seats, provenance=S),
            coach_make=Attr(value=make, provenance=S),
            berth_types=Attr(value=berths, provenance=S) if berths else Attr.unknown(),
            operator_id=Attr(value=op, provenance=S),
            operator_name=Attr(value=f"{op} (demo)", provenance=S),
        ),
        sid=f"{ac}{seats}{make}{op}",
    )


def fields(fs):
    return {f["field"]: {v["value"]: v["count"] for v in f["values"]} for f in fs}


def test_facets_only_from_present_values():
    opts = [bus(True, ["seater"]), bus(False, ["seater"], make="tata")]
    f = fields(facets.compute(opts))
    assert f["ac"] == {True: 1, False: 1}
    assert "berth_types" not in f  # no sleepers
    assert "semi_sleeper" not in f["seat_types"]  # zero-count values never appear
    assert "layout" not in f  # no option knows its layout


def test_mixed_coach_matches_sleeper_and_seater():
    mixed = bus(True, ["sleeper", "seater"], berths=["single"])
    opts = [mixed, bus(True, ["seater"])]
    assert facets.apply(opts, facets.parse_filters("seat_types:sleeper")) == [mixed]
    assert len(facets.apply(opts, facets.parse_filters("seat_types:seater"))) == 2
    assert "berth_types" in fields(facets.compute(opts))


def test_or_within_and_across():
    a = bus(True, ["sleeper"], make="volvo")
    b = bus(True, ["seater"], make="scania")
    c = bus(False, ["sleeper"], make="tata")
    got = facets.apply([a, b, c], facets.parse_filters("seat_types:sleeper,seater;ac:true"))
    assert got == [a, b]
    assert facets.apply([a, b, c], facets.parse_filters("coach_make:volvo,tata;ac:false")) == [c]


def test_live_road_estimate_has_no_facets():
    assert facets.compute([road("a", "b")]) == []
