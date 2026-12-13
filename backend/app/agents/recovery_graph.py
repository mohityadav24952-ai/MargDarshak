"""Recovery Advisor wording (§3.3 draft_recommendation). Options, fees and feasibility come from code
(recovery_service); the LLM may only order and explain them. Unknown option IDs are dropped; if the model
fails or returns nothing valid, the deterministic explanation is kept. Input: option facts only (no
traveller data, no user text), so Gemini is allowed first in this chain.

Waiting for the decision/approval is durable in recovery_cases + approvals (the Saga coordinator checks the
approval itself), so no LangGraph interrupt is needed (D-013).
"""

from __future__ import annotations

import json

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.agents.llm.router import AllProvidersFailed, Router
from app.agents.planner_graph import prompt
from app.agents.state import RecoveryState


class Draft(BaseModel):
    order: list[str] = Field(default_factory=list, max_length=10)
    text: str = Field(max_length=900)


def facts(options: list[dict]) -> list[dict]:
    keep = (
        "id",
        "kind",
        "title",
        "cost_delta_minor",
        "fees_minor",
        "requires_approval",
        "provenance_summary",
        "contains_simulated",
        "arrival_change_min",
    )
    return [
        {k: o.get(k) for k in keep}
        | {"risk": o["feasibility"].get("risk_level"), "margin_min": o["feasibility"].get("margin_min")}
        for o in options
    ]


def build_graph(router: Router):
    async def draft(s: RecoveryState) -> RecoveryState:
        opts = s.get("options") or []
        if not opts:
            return {}
        try:
            d, res = await router.complete_json(
                "draft_recommendation",
                [
                    {
                        "role": "system",
                        "content": prompt("draft_recommendation", facts=json.dumps(facts(opts))),
                    },
                    {"role": "user", "content": "Order and explain the options."},
                ],
                lambda x: Draft.model_validate(x),
            )
        except AllProvidersFailed:
            return {}
        ids = {o["id"] for o in opts}
        order = [i for i in d.order if i in ids]
        text = d.text.strip()
        return {
            "order": order,
            "recommendation_text": text or s.get("recommendation_text"),
            "llm_trace": [res.trace() | {"task": "draft_recommendation"}],
        }

    g = StateGraph(RecoveryState)
    g.add_node("draft_recommendation", draft)
    g.add_edge(START, "draft_recommendation")
    g.add_edge("draft_recommendation", END)
    return g.compile()


async def reword(
    router: Router, options: list[dict], deterministic_text: str | None
) -> tuple[list[dict], str | None, bool]:
    """Returns (options possibly reordered, text, used_llm)."""
    out = await build_graph(router).ainvoke({"options": options, "recommendation_text": deterministic_text})
    order = out.get("order") or []
    if not order:
        return options, deterministic_text, False
    rank = {i: k for k, i in enumerate(order)}
    return sorted(options, key=lambda o: rank.get(o["id"], len(rank))), out.get("recommendation_text"), True
