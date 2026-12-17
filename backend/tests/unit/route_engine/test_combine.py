"""§13.3: beam join drops sub-buffer connections; hard vs preference budget/deadline; egress; flexible legs."""

from datetime import timedelta

from app.domain.enums import Strictness
from app.domain.models import StrictnessSet
from app.route_engine.combine import beam_join
from app.route_engine.feasibility import check
from tests.factories import ctx, dt, flight, requirements, road, simbus, train


def test_drops_sub_buffer_connection():
    c = ctx(transfer=60)
    bus = simbus("a", "b", dt(7), dur=360)  # arrives 13:00
    too_soon = flight("b", "d", dt(15))  # needs 120+60+60 = 240 → by 17:00
    ok = flight("b", "d", dt(18, 30))
    out = beam_join([[bus], [too_soon, ok]], c, "T1")
    assert [it.legs[1].depart_at for it in out] == [dt(18, 30)]
    assert c.stats["buffer"] == 1
    t = out[0].transfers[0]
    assert t.required_buffer_min == 240 and t.margin_min == 90


def test_hard_vs_preference_budget():
    expensive = flight("a", "d", dt(9), price=9000)
    hard = ctx(requirements(budget_max_minor=800000))
    assert beam_join([[expensive]], hard, "T0") == []
    pref = ctx(requirements(budget_max_minor=800000, strictness=StrictnessSet(budget=Strictness.PREFERENCE)))
    out = beam_join([[expensive]], pref, "T0")
    assert out and "OVER_BUDGET" in out[0].flags
    way_over = flight("a", "d", dt(9), price=9300)  # > 115%
    assert beam_join([[way_over]], pref, "T0") == []


def test_deadline_hard_vs_preference_with_city_centre_egress():
    f = flight("a", "d", dt(9), dur=160)  # arrives 11:40
    hard = ctx(requirements(arrive_by=dt(12)), egress=45)  # + egress 45 → 12:25 > 12:00
    assert beam_join([[f]], hard, "T0") == []
    pref = ctx(
        requirements(arrive_by=dt(12), strictness=StrictnessSet(arrive_by=Strictness.PREFERENCE)), egress=45
    )
    out = beam_join([[f]], pref, "T0")
    assert out and "LATE" in out[0].flags
    pt = ctx(requirements(arrive_by=dt(12), arrive_by_point="station_or_airport"), egress=45)
    assert beam_join([[f]], pt, "T0")


def test_flexible_leg_scheduled_backwards():
    c = ctx(transfer=60)
    out = beam_join([[road("a", "b", dur=300)], [flight("b", "d", dt(18))]], c, "T1")
    it = out[0]
    first = it.legs[0]
    # buffer bus→flight 240; SAFE margin 60 → arrive 13:00, depart 08:00
    assert first.arrive_at == dt(13) and first.depart_at == dt(8)
    assert it.transfers[0].margin_min == 60


def test_flexible_backwards_respects_earliest_departure():
    c = ctx(requirements(depart_window={"from": "07:00", "to": "23:59"}), transfer=60)
    out = beam_join([[road("a", "b", dur=300)], [flight("b", "d", dt(14))]], c, "T1")
    # latest departure 14:00-240-300 = 05:00 < 07:00 → infeasible
    assert out == [] and c.stats["buffer"] == 1
    out = beam_join([[road("a", "b", dur=300)], [flight("b", "d", dt(16, 30))]], c, "T1")
    # latest 07:30 ≥ 07:00; SAFE target 06:30 < 07:00 → depart 07:00, margin 30
    assert out[0].legs[0].depart_at == dt(7) and out[0].transfers[0].margin_min == 30


def test_flexible_last_leg_scheduled_forward():
    c = ctx(transfer=30)
    f = flight("a", "b", dt(9), dur=120)  # arrives 11:00
    out = beam_join([[f], [road("b", "d", dur=200)]], c, "T1")
    last = out[0].legs[1]
    # required 45 + 30 transfer, then a SAFE 60 min margin: no flexible leg is "0 min spare" by construction
    assert last.depart_at == dt(11) + timedelta(minutes=45 + 30 + 60)
    assert out[0].transfers[0].margin_min == 60
    assert str(out[0].transfers[0].risk) == "SAFE"


def test_flexible_last_leg_margin_shrinks_for_a_hard_deadline():
    f = flight("a", "b", dt(9), dur=120)  # arrives 11:00; earliest road departure 12:15
    c = ctx(requirements(arrive_by=dt(16), arrive_by_point="station_or_airport"), transfer=30)
    out = beam_join([[f], [road("b", "d", dur=200)]], c, "T1")
    last = out[0].legs[1]
    # 16:00 - 200 min = 12:40 latest departure: 25 min spare, not 60, and still on time
    assert last.depart_at == dt(12, 40) and last.arrive_at <= dt(16)
    assert out[0].transfers[0].margin_min == 25


def test_two_flexible_legs_merged():
    c = ctx()
    out = beam_join([[road("a", "b", dur=100)], [road("b", "d", dur=200)]], c, "T1")
    assert len(out[0].legs) == 1
    merged = out[0].legs[0]
    assert merged.duration_min == 300 and merged.from_city == "a" and merged.to_city == "d"
    assert merged.price.min_minor == 60000


def test_wait_over_12h_pruned_unless_overnight_allowed():
    early = flight("a", "b", dt(6), dur=60)
    late = train("b", "d", dt(21))
    assert beam_join([[early], [late]], ctx(), "T1") == []
    out = beam_join([[early], [late]], ctx(requirements(allow_overnight_layover=True)), "T1")
    assert out


def test_overnight_layover_flag():
    a = flight("a", "b", dt(20), dur=60)  # 21:00
    b = train("b", "d", dt(6, 0, day=1))
    out = beam_join([[a], [b]], ctx(requirements(allow_overnight_layover=True)), "T1")
    assert "OVERNIGHT_LAYOVER" in out[0].flags and out[0].transfers[0].overnight_layover


def test_overnight_crossing_midnight_train():
    t = train("a", "d", dt(22), dur=10 * 60)
    out = beam_join([[t]], ctx(), "T0")
    assert out[0].arrive_at == dt(8, 0, day=1)


def test_feasibility_reports_broken_rules_for_swaps():
    from app.domain.models import Itinerary
    from app.route_engine.combine import build_transfers

    c = ctx(transfer=60)
    legs = (simbus("a", "b", dt(7), dur=360), flight("b", "d", dt(15)))
    it = Itinerary(legs=legs)
    it.transfers = build_transfers(legs, c)
    v = check(it, c.req)
    assert v[0].code == "BUFFER" and "120 min < 240 min required" in v[0].message
