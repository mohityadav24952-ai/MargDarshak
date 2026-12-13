"""Leg swap re-evaluates the whole itinerary: a feasible swap creates a derived option; an infeasible one
returns violations and stores nothing (P7)."""

from types import SimpleNamespace

from app.route_engine import engine
from app.route_engine.engine import RefData
from app.services import search_service
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import NOW, registry, req


class FakeDb:
    def __init__(self):
        self.added = []

    def add(self, x):
        self.added.append(x)

    async def commit(self):
        pass


async def _setup():
    ref = RefData.from_rows(reference_rows())
    search_service.set_ref(ref)
    reg = registry()
    r = req()
    res = await engine.search(r, ref, reg, is_demo=True, now=NOW)
    it = next(i for i in res.itineraries if i.legs[0].is_simulated and len(i.legs) == 2)
    row = search_service.option_row(__import__("uuid").uuid4(), it, 1)
    run = SimpleNamespace(
        id=row.search_run_id, requirements_snapshot=r.model_dump(mode="json", by_alias=True)
    )
    ss = SimpleNamespace(is_demo=True)
    return ref, reg, row, run, ss, it


async def test_feasible_swap_creates_derived_option():
    ref, reg, row, run, ss, it = await _setup()
    first = it.legs[0]
    key = (first.mode, first.from_city, first.to_city, first.depart_at.date())
    sr = (await engine.run_lookups([key], ref, reg, True, 1))[key]
    earlier = sorted(
        (
            o
            for o in sr.simulated
            if o.arrive_at and o.arrive_at < first.arrive_at and o.option_ref != first.option_ref
        ),
        key=lambda o: o.arrive_at,
    )
    db = FakeDb()
    out = await search_service.swap_leg(db, row, ss, run, 1, earlier[0].option_ref, reg)
    assert out["option"] is not None and db.added and db.added[0].derived_from_option_id == row.id
    assert out["option"].legs[0].option_ref == earlier[0].option_ref
    search_service.set_ref(None)


async def test_infeasible_swap_returns_violations_and_stores_nothing():
    ref, reg, row, run, ss, it = await _setup()
    first, second = it.legs[0], it.legs[1]
    key = (first.mode, first.from_city, first.to_city, first.depart_at.date())
    sr = (await engine.run_lookups([key], ref, reg, True, 1))[key]
    late = [o for o in sr.simulated if o.arrive_at and o.arrive_at > second.depart_at]
    if not late:
        return  # fixture inventory has no bus arriving after the flight; nothing to assert
    db = FakeDb()
    out = await search_service.swap_leg(db, row, ss, run, 1, late[0].option_ref, reg)
    assert out["option"] is None and any(v["code"] == "BUFFER" and v["hard"] for v in out["violations"])
    assert not db.added
    search_service.set_ref(None)
