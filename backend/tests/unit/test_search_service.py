"""Requirements validation, option persistence round-trip, interrupted detection, alternatives, handoff."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.domain.enums import Mode, Provenance
from app.domain.models import DepartWindow, Passengers, RequirementsPatch, TripRequirements
from app.errors import Conflict
from app.providers.base import QuotaExhausted
from app.route_engine import engine
from app.route_engine.engine import RefData
from app.services import requirements_service as rs
from app.services import search_service as svc
from tests.helpers import reference_rows
from tests.unit.route_engine.test_engine import NOW, registry, req

TODAY = date(2027, 1, 10)


def test_validate_missing_and_conflicts():
    v = rs.validate(TripRequirements(), today=TODAY)
    assert v.missing_fields == ["origin_id", "destination_id", "depart_date", "passengers"]
    assert v.status == "collecting"
    bad = TripRequirements(
        origin_id="city:delhi",
        destination_id="city:delhi",
        depart_date=date(2027, 1, 5),
        passengers=Passengers(adults=1),
        return_date=date(2027, 1, 1),
    )
    v = rs.validate(bad, today=TODAY, known_ids={"city:delhi"})
    assert {"SAME_ORIGIN_DESTINATION", "DEPART_DATE_IN_PAST", "RETURN_BEFORE_DEPART"} <= set(v.conflicts)
    assert v.status == "conflict"
    ok = req()
    assert rs.validate(ok, today=TODAY, known_ids={"city:dehradun", "city:bengaluru"}).status == "ready"
    assert "UNKNOWN_ORIGIN_ID" in rs.validate(ok, today=TODAY, known_ids={"city:bengaluru"}).conflicts
    w = ok.model_copy(update={"depart_window": DepartWindow.model_validate({"from": "10:00", "to": "09:00"})})
    assert "EMPTY_DEPART_WINDOW" in rs.validate(w, today=TODAY).conflicts


def test_apply_patch_keeps_earlier_answers():
    cur = req(budget_max_minor=800000)
    new = rs.apply_patch(cur, RequirementsPatch(passengers=Passengers(adults=2), origin_text="ddn"))
    assert new.passengers.adults == 2 and new.budget_max_minor == 800000 and new.origin_id == "city:dehradun"


@pytest.fixture(scope="module")
def ref() -> RefData:
    r = RefData.from_rows(reference_rows())
    svc.set_ref(r)
    yield r
    svc.set_ref(None)


async def _results(ref, demo=True):
    return await engine.search(req(), ref, registry(), is_demo=demo, now=NOW)


async def test_option_roundtrip_and_view(ref):
    res = await _results(ref)
    run_id = uuid.uuid4()
    rows = [svc.option_row(run_id, it, i + 1) for i, it in enumerate(res.itineraries)]
    for row, it in zip(rows, res.itineraries, strict=True):
        legs = svc.load_legs(row.legs)
        assert legs == list(it.legs)  # attribute union (flight/train/bus) survives JSON
        row.derived_from_option_id = None
        out = svc.option_out(row, True)
        assert len(out.legs) == len(it.legs) and len(out.connections) == len(it.transfers)
        assert out.contains_simulated == it.contains_simulated
        if it.contains_simulated:
            assert out.provenance_summary == "SIMULATED"
        assert out.arrive_city_centre_at is not None
        for lo in out.legs:
            assert lo.provenance.schedule.label  # every leg carries labels
    sim = next(r for r in rows if r.contains_simulated)
    bus = svc.option_out(sim, True).legs[0]
    assert bus.is_simulated and bus.summary.startswith(("AC", "Non-AC"))


def test_interrupted_detection():
    now = datetime(2027, 1, 10, 9, 0)
    run = SimpleNamespace(status="running", heartbeat_at=now - timedelta(seconds=61))
    assert svc.is_interrupted(run, now)
    run.heartbeat_at = now - timedelta(seconds=10)
    assert not svc.is_interrupted(run, now)
    run.status = "done"
    run.heartbeat_at = now - timedelta(hours=1)
    assert not svc.is_interrupted(run, now)


def _ctx(rows_its, is_demo):
    row = rows_its
    ss = SimpleNamespace(is_demo=is_demo)
    run = SimpleNamespace(requirements_snapshot=req().model_dump(mode="json", by_alias=True))
    return row, ss, run


async def test_alternatives_groups_and_facets(ref):
    res = await _results(ref)
    it = next(i for i in res.itineraries if i.contains_simulated)
    row = svc.option_row(uuid.uuid4(), it, 1)
    _, ss, run = _ctx(row, True)
    out = await svc.alternatives(None, row, ss, run, 1, None, registry=registry())
    kinds = [g.kind for g in out.groups]
    assert kinds == ["real", "handoff", "simulated"]
    sim = out.groups[2]
    assert sim.label == "Demo inventory, not real buses" and sim.options
    assert {f["field"] for f in out.facets} >= {"ac", "seat_types", "operator_id"}
    filtered = await svc.alternatives(None, row, ss, run, 1, "ac:true", "price", registry=registry())
    assert all(o.attributes["ac"]["value"] is True for o in filtered.groups[2].options)
    prices = [o.price.min_minor for o in filtered.groups[2].options]
    assert prices == sorted(prices)
    # the same option viewed from a Live session never shows simulated groups or facets
    live = await svc.alternatives(
        None, row, SimpleNamespace(is_demo=False), run, 1, None, registry=registry()
    )
    assert [g.kind for g in live.groups] == ["real", "handoff"]
    assert live.facets == [] and live.facets_note == svc.LIVE_BUS_FACETS_NOTE


async def test_handoff_links(ref):
    res = await _results(ref, demo=False)
    it = next(i for i in res.itineraries if any(leg.mode == Mode.FLIGHT for leg in i.legs))
    row = svc.option_row(uuid.uuid4(), it, 1)
    seq = next(i + 1 for i, leg in enumerate(it.legs) if leg.mode == Mode.FLIGHT)
    reg = registry()
    out = await svc.handoff_links(row, seq, reg)
    assert out.links and "google.com/travel/flights" in out.links[0].url  # no ignav offer id in fixture

    leg = it.legs[seq - 1].model_copy(update={"offer_id": "ig-1"})
    legs = list(it.legs)
    legs[seq - 1] = leg
    it2 = type(it)(legs=tuple(legs), transfers=it.transfers, metrics=it.metrics, label=it.label)
    row2 = svc.option_row(uuid.uuid4(), it2, 1)

    class FS:
        async def booking_links(self, oid):
            raise QuotaExhausted("cap")

    reg.flight_search = FS()
    out = await svc.handoff_links(row2, seq, reg)
    assert "quota" in out.note and out.links[0].url.startswith("https://www.google.com/travel/flights")

    sim_it = next(i for i in (await _results(ref)).itineraries if i.contains_simulated)
    with pytest.raises(Conflict):
        await svc.handoff_links(svc.option_row(uuid.uuid4(), sim_it, 1), 1, reg)
    train_it = next((i for i in res.itineraries if any(leg.mode == Mode.TRAIN for leg in i.legs)), None)
    if train_it:
        tseq = next(i + 1 for i, leg in enumerate(train_it.legs) if leg.mode == Mode.TRAIN)
        t = await svc.handoff_links(svc.option_row(uuid.uuid4(), train_it, 1), tseq, reg)
        assert "irctc" in t.links[0].url


def test_explanation_deterministic(ref):
    assert svc.explanation([]) is None


def test_provenance_labels_listed():
    assert Provenance.SIMULATED.value == "SIMULATED"


def test_station_searches_from_its_city(ref):
    r = svc.to_city_requirements(req(origin_id="stn:DDN", destination_id="apt:BLR"), ref)
    assert (r.origin_id, r.destination_id) == ("city:dehradun", "city:bengaluru")
    with pytest.raises(svc.PlaceNotSearchable):
        svc.to_city_requirements(req(origin_id="stn:NOWHERE"), ref)


async def test_enrich_replaces_only_the_explanation_and_clears_pending(monkeypatch):
    """D-029: results are stored with the template text; the LLM wording follows and touches nothing else."""
    import contextlib
    import uuid

    import app.db as appdb

    stored = {}

    class FakeDb:
        async def execute(self, stmt):
            stored.update(stmt.compile().params)

    @contextlib.asynccontextmanager
    async def fake_scope():
        yield FakeDb()

    async def fake_llm(its, fallback):
        return "AI wording"

    monkeypatch.setattr(appdb, "session_scope", fake_scope)
    monkeypatch.setattr(svc, "explain_llm", fake_llm)
    stats = {
        "explanation": "template",
        "explanation_pending": True,
        "templates": 3,
        "timing_ms": {"search": 10},
    }
    await svc.enrich_explanation(uuid.uuid4(), [], stats)
    new = stored["stats"]
    assert new["explanation"] == "AI wording" and new["explanation_pending"] is False
    assert new["templates"] == 3 and new["timing_ms"]["search"] == 10 and "explain" in new["timing_ms"]


async def test_enrich_failure_keeps_the_template(monkeypatch):
    import contextlib
    import uuid

    import app.db as appdb

    stored = {}

    class FakeDb:
        async def execute(self, stmt):
            stored.update(stmt.compile().params)

    @contextlib.asynccontextmanager
    async def fake_scope():
        yield FakeDb()

    async def boom(its, fallback):
        raise RuntimeError("provider down")

    monkeypatch.setattr(appdb, "session_scope", fake_scope)
    monkeypatch.setattr(svc, "explain_llm", boom)
    await svc.enrich_explanation(uuid.uuid4(), [], {"explanation": "template", "explanation_pending": True})
    assert stored["stats"]["explanation"] == "template" and stored["stats"]["explanation_pending"] is False
