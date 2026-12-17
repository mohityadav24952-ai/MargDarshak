"""LangGraph recovery advisor: the LLM may only order and explain code-made options (§3.3, D-013)."""

from __future__ import annotations

from types import SimpleNamespace

from app.agents.llm.router import AllProvidersFailed
from app.agents.recovery_graph import facts, reword


def _opt(i, kind="REBOOK"):
    return {
        "id": i,
        "kind": kind,
        "title": f"Option {i}",
        "cost_delta_minor": 0,
        "fees_minor": 0,
        "requires_approval": False,
        "provenance_summary": "LIVE",
        "contains_simulated": False,
        "arrival_change_min": 30,
        "feasibility": {"risk_level": "LOW", "margin_min": 40},
        "travellers": [{"full_name": "Secret Person"}],
    }


class FakeRouter:
    def __init__(self, reply=None, fail=False):
        self.reply, self.fail, self.calls = reply, fail, []

    async def complete_json(self, task, messages, validate):
        self.calls.append((task, messages))
        if self.fail:
            raise AllProvidersFailed(task, [])
        return validate(self.reply), SimpleNamespace(trace=lambda: {"provider": "fake"})


async def test_graph_reorders_known_options_and_drops_invented_ids():
    r = FakeRouter({"order": ["o2", "ghost", "o1"], "text": "Take option 2."})
    opts, text, used = await reword(r, [_opt("o1"), _opt("o2")], "deterministic")
    assert [o["id"] for o in opts] == ["o2", "o1"] and text == "Take option 2." and used
    assert len(opts) == 2  # nothing invented, nothing lost


async def test_llm_failure_keeps_order_and_deterministic_text():
    opts, text, used = await reword(FakeRouter(fail=True), [_opt("o1"), _opt("o2")], "deterministic")
    assert [o["id"] for o in opts] == ["o1", "o2"] and text == "deterministic" and not used


async def test_only_invented_ids_counts_as_no_llm_result():
    opts, text, used = await reword(FakeRouter({"order": ["ghost"], "text": "x"}), [_opt("o1")], "det")
    assert not used and text == "det"


async def test_no_options_never_calls_the_llm():
    r = FakeRouter({"order": [], "text": "x"})
    opts, text, used = await reword(r, [], "det")
    assert r.calls == [] and opts == [] and not used


async def test_only_option_facts_reach_the_llm_never_traveller_data():
    r = FakeRouter({"order": ["o1"], "text": "ok"})
    await reword(r, [_opt("o1")], "det")
    prompt = str(r.calls[0][1])
    assert "Secret Person" not in prompt and "travellers" not in facts([_opt("o1")])[0]
