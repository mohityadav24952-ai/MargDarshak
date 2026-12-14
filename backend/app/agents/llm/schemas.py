"""Strict JSON schemas for structured LLM tasks (D-022).

Sent as `response_format: json_schema, strict: true` only to models that support constrained decoding (Groq
gpt-oss); every other provider gets JSON mode or the prompt alone. The Pydantic models in the callers still
validate every answer, so a schema here can only make output more reliable, never bypass validation.

Strict-mode rules followed: every property is listed in `required`, `additionalProperties` is false, optional
values are expressed as a union with "null", and no length/format keywords are used.
"""

from __future__ import annotations

from typing import Any


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _nullable(t: str, **kw: Any) -> dict[str, Any]:
    return {"type": [t, "null"], **kw}


INTENTS = ["requirements", "policy", "select", "smalltalk"]

SCHEMAS: dict[str, dict[str, Any]] = {
    "classify_intent": _obj({"intent": {"type": "string", "enum": INTENTS}}),
    "extract_requirements": _obj(
        {
            "origin": _nullable("string"),
            "destination": _nullable("string"),
            "depart_date": _nullable("string", description="YYYY-MM-DD"),
            "return_date": _nullable("string", description="YYYY-MM-DD"),
            "adults": _nullable("integer"),
            "children": _nullable("integer"),
            "budget_max_rupees": _nullable("integer"),
            "arrive_by": _nullable("string", description="ISO datetime with +05:30 offset"),
            "modes": {
                "type": ["array", "null"],
                "items": {"type": "string", "enum": ["FLIGHT", "TRAIN", "BUS"]},
            },
            "comfort": {"type": ["string", "null"], "enum": ["budget", "balanced", "comfort", None]},
            "hotel_nights": _nullable("integer"),
        }
    ),
    "rag_answer": _obj(
        {"answer": {"type": "string"}, "citations": {"type": "array", "items": {"type": "string"}}}
    ),
    "draft_recommendation": _obj(
        {"order": {"type": "array", "items": {"type": "string"}}, "text": {"type": "string"}}
    ),
}


def schema_for(task: str) -> tuple[str, dict[str, Any]] | None:
    s = SCHEMAS.get(task)
    return (task, s) if s is not None else None
