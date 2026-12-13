"""§13.3 ranking: Pareto, dedup + 60-min variants, labels, diversity, post-filters, sim confidence, reasons."""

from app.domain.enums import SortProfile
from app.domain.models import Itinerary
from app.route_engine.combine import build_transfers
from app.route_engine.ranking import dedup, pareto, rank
from app.route_engine.scoring import compute
from tests.factories import ctx, dt, flight, requirements, simbus, train


def mk(*legs, c=None):
    c = c or ctx(transfer=30)
    it = Itinerary(legs=tuple(legs), template="T1" if len(legs) > 1 else "T0")
    it.transfers = build_transfers(it.legs, c)
    it.metrics = compute(it, 1, dt(0), lambda loc: 0)
    return it


def test_pareto_front():
    cheap_slow = mk(train("a", "d", dt(6), dur=900))
    fast_dear = mk(flight("a", "d", dt(9), price=9000))
    dominated = mk(flight("a", "d", dt(10), price=9500, dur=200))
    front = pareto([cheap_slow, fast_dear, dominated])
    assert cheap_slow in front and fast_dear in front and dominated not in front


def test_dedup_signature_and_60min_variants():
    a = mk(flight("a", "d", dt(9), sid="X1"))
    a2 = mk(flight("a", "d", dt(9), sid="X1"))
    b = mk(flight("a", "d", dt(9, 45), sid="X2"))
    c = mk(flight("a", "d", dt(13), sid="X3"))
    out = dedup([a, a2, b, c])
    assert len(out) == 2
    assert any(len(g.variants) == 1 for g in out)


def test_labels_and_reasons_and_post_filter():
    req = requirements()
    t = mk(train("a", "d", dt(6), dur=500))
    f = mk(flight("a", "d", dt(9), price=6000))
    absurd = mk(train("a", "d", dt(6), dur=3000, number="999"))  # > 2×fastest + 4h
    out = rank([t, f, absurd], req)
    labels = {it.label for it in out}
    assert absurd not in out
    assert "cheapest" in labels or any(it.label == "recommended" for it in out)
    cheapest = min(out, key=lambda it: it.metrics.cost_mid)
    codes = {r["code"] for r in cheapest.reasons}
    assert "CONTAINS_ESTIMATED_FARE" in codes and "TIMETABLE_SNAPSHOT" in codes


def test_simulated_never_outranks_equal_real_option():
    real = mk(simbus("a", "d", dt(9), sid="r").model_copy(update={"is_simulated": False}))
    sim = mk(simbus("a", "d", dt(12), sid="s"))  # >60 min apart: not a variant
    real.legs = (real.legs[0].model_copy(update={"provenance": flight("a", "d", dt(9)).provenance}),)
    real.metrics = compute(real, 1, dt(0), lambda loc: 0)
    out = rank([sim, real], requirements(), SortProfile.BALANCED)
    assert out[0] is real
    sim_card = next(it for it in out if it is sim)
    assert any(r["code"] == "CONTAINS_SIMULATED_LEG" for r in sim_card.reasons)


def test_snapshot_train_into_flight_never_recommended():
    combo = mk(train("a", "b", dt(5), dur=180), flight("b", "d", dt(12), price=3000))
    direct = mk(flight("a", "d", dt(11), price=7000, dur=200))
    out = rank([combo, direct], requirements())
    rec = next(it for it in out if it.label == "recommended")
    assert rec is direct


def test_diversity_up_to_six():
    its = [mk(flight("a", "d", dt(6 + i), price=5000 + 100 * i, sid=f"F{i}")) for i in range(5)]
    its += [mk(train("a", "d", dt(6 + i), dur=500, number=f"T{i}")) for i in range(3)]
    out = rank(its, requirements())
    assert 1 <= len(out) <= 6
    assert len({it.shape for it in out}) >= 2
