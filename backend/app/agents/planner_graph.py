"""Travel Planner graph (§3.2): ingest → classify → (policy → RAG) | (requirements → extract → validate →
clarify | search) | (select → respond). Every LLM node has a deterministic fallback; the graph never invents
options, prices or schedules and never touches booking state.

State lives in our own tables (search_sessions.requirements, chat_messages), so each turn is a fresh graph run
over persisted state; no LangGraph checkpoint is needed for correctness (D-013). `history` holds the last few
PII-scrubbed turns (D-022); it is sent only with user-text tasks, which never route to Gemini.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents import fallbacks
from app.agents.llm.router import AllProvidersFailed, Router
from app.agents.state import PlannerState

PROMPTS = Path(__file__).parent / "prompts"


def prompt(name: str, **kw) -> str:
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


class LlmExtraction(BaseModel):
    """What the extraction prompt may return; validated strictly, unknown keys ignored."""

    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(None, max_length=80)
    destination: str | None = Field(None, max_length=80)
    depart_date: date | None = None
    return_date: date | None = None
    adults: int | None = Field(None, ge=1, le=9)
    children: int | None = Field(None, ge=0, le=9)
    budget_max_rupees: int | None = Field(None, gt=0, le=10_000_000)
    arrive_by: str | None = None
    modes: list[str] | None = None
    comfort: str | None = None
    hotel_nights: int | None = Field(None, ge=1, le=30)


class Intent(BaseModel):
    intent: str


def to_patch(x: LlmExtraction, lookup, unresolved: list[str]) -> dict[str, Any]:
    patch: dict[str, Any] = {}
    for key, text_key in (("origin", "origin_id"), ("destination", "destination_id")):
        v = getattr(x, key)
        if v:
            loc = lookup(v)
            if loc:
                patch[text_key] = loc
            else:
                unresolved.append(v)
    if x.depart_date:
        patch["depart_date"] = x.depart_date.isoformat()
    if x.return_date:
        patch["return_date"] = x.return_date.isoformat()
    if x.adults or x.children is not None:
        patch["passengers"] = {"adults": x.adults or 1, "children": x.children or 0}
    if x.budget_max_rupees:
        patch["budget_max_minor"] = x.budget_max_rupees * 100
    if x.arrive_by:
        patch["arrive_by"] = x.arrive_by
    if x.modes:
        ms = [m.upper() for m in x.modes if m.upper() in ("FLIGHT", "TRAIN", "BUS")]
        if ms:
            patch["modes"] = ms
    if x.comfort in ("budget", "balanced", "comfort"):
        patch["comfort"] = x.comfort
    if x.hotel_nights:
        patch["hotel"] = {"needed": True, "nights": x.hotel_nights}
    return patch


def build_graph(router: Router, *, lookup, validate, rag, today: date, results_qa=None):
    """validate(requirements_dict, patch) -> (requirements, missing, conflicts, ready);
    rag(question) -> (answer, citations); results_qa(question, history) -> (reply, trace) or None."""

    def convo(s: PlannerState, system: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": system},
            *(s.get("history") or []),
            {"role": "user", "content": s["last_user_text"]},
        ]

    async def classify(s: PlannerState) -> PlannerState:
        if s.get("explicit_intent"):
            return {"intent": s["explicit_intent"]}
        fb = fallbacks.classify_intent(s["last_user_text"])
        if fb == "policy":  # keyword policy routing is reliable and saves a call
            return {"intent": "policy"}
        try:
            out, res = await router.complete_json(
                "classify_intent",
                convo(s, prompt("classify_intent")),
                lambda d: Intent.model_validate(d),
            )
            intent = out.intent if out.intent in ("requirements", "policy", "select", "smalltalk") else fb
            return {
                "intent": intent,
                "llm_trace": [*s.get("llm_trace", []), res.trace() | {"task": "classify_intent"}],
            }
        except AllProvidersFailed:
            return {"intent": fb}

    async def extract(s: PlannerState) -> PlannerState:
        unresolved: list[str] = []
        known = {k: v for k, v in (s.get("requirements") or {}).items() if v not in (None, [], {}, "")}
        try:
            x, res = await router.complete_json(
                "extract_requirements",
                convo(
                    s,
                    prompt(
                        "extract_requirements",
                        today=today.isoformat(),
                        weekday=today.strftime("%A"),
                        known=json.dumps(known, default=str)[:600],
                    ),
                ),
                lambda d: LlmExtraction.model_validate(d),
            )
            patch = to_patch(x, lookup, unresolved)
            trace = [*s.get("llm_trace", []), res.trace() | {"task": "extract_requirements"}]
        except (AllProvidersFailed, ValidationError):
            patch, trace = (
                fallbacks.extract(s["last_user_text"], today, lookup),
                [*s.get("llm_trace", []), {"task": "extract_requirements", "fallback": "regex"}],
            )
        # the deterministic extractor fills anything the model missed (never overrides it)
        for k, v in fallbacks.extract(s["last_user_text"], today, lookup).items():
            patch.setdefault(k, v)
        return {"patch": patch, "unresolved_places": unresolved, "llm_trace": trace}

    async def validate_node(s: PlannerState) -> PlannerState:
        req, missing, conflicts, ready = await validate(s.get("requirements") or {}, s.get("patch") or {})
        return {"requirements": req, "missing_fields": missing, "conflicts": conflicts, "start_search": ready}

    async def clarify(s: PlannerState) -> PlannerState:
        missing, conflicts = s.get("missing_fields") or [], s.get("conflicts") or []
        unresolved = s.get("unresolved_places") or []
        if unresolved:
            return {
                "reply": f"I couldn't find “{unresolved[0]}” in our list of places. Could you name the nearest city?",
                "clarification": "unresolved_place",
            }
        template = fallbacks.clarification(missing, conflicts)
        try:
            res = await router.complete(
                "ask_clarification",
                [
                    {
                        "role": "system",
                        "content": prompt(
                            "ask_clarification",
                            facts=json.dumps({"missing": missing[:1], "conflicts": conflicts}),
                        ),
                    },
                    {"role": "user", "content": "Write the question."},
                ],
            )
            text = res.text.strip().strip('"')[:240] or template
            trace = [*s.get("llm_trace", []), res.trace() | {"task": "ask_clarification"}]
        except AllProvidersFailed:
            text, trace = template, s.get("llm_trace", [])
        return {
            "reply": text,
            "clarification": missing[0] if missing else (conflicts[0] if conflicts else None),
            "llm_trace": trace,
        }

    async def ready(s: PlannerState) -> PlannerState:
        return {
            "reply": "Got it. Searching flights, trains and buses now; results appear below as they arrive."
        }

    async def policy(s: PlannerState) -> PlannerState:
        answer, citations = await rag(s["last_user_text"])
        return {"reply": answer, "citations": citations}

    async def respond(s: PlannerState) -> PlannerState:
        if results_qa is not None:
            reply, trace = await results_qa(s["last_user_text"], s.get("history") or [])
            return {"reply": reply, "llm_trace": [*s.get("llm_trace", []), trace]}
        return {
            "reply": "Open a route to see why it ranks where it does: each card lists its reasons, "
            "connection margins and data sources. I only use the facts shown there."
        }

    async def smalltalk(s: PlannerState) -> PlannerState:
        return {"reply": "Namaste! Tell me where you're going, when, and how many people are travelling."}

    g = StateGraph(PlannerState)
    for name, fn in (
        ("classify", classify),
        ("extract", extract),
        ("validate", validate_node),
        ("clarify", clarify),
        ("ready", ready),
        ("policy", policy),
        ("respond", respond),
        ("smalltalk", smalltalk),
    ):
        g.add_node(name, fn)
    g.add_edge(START, "classify")
    g.add_conditional_edges(
        "classify",
        lambda s: {"policy": "policy", "select": "respond", "smalltalk": "smalltalk"}.get(
            s["intent"], "extract"
        ),
    )
    g.add_edge("extract", "validate")
    g.add_conditional_edges(
        "validate",
        lambda s: "ready" if s.get("start_search") and not s.get("unresolved_places") else "clarify",
    )
    for n in ("clarify", "ready", "policy", "respond", "smalltalk"):
        g.add_edge(n, END)
    return g.compile()
