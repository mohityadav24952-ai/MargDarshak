"""Agent state schemas (§3.4)."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class PlannerState(TypedDict, total=False):
    search_session_id: str
    is_demo: bool
    last_user_text: str  # already PII-scrubbed
    history: list[dict[str, str]]  # last few scrubbed turns, oldest first (user-text tasks only)
    explicit_intent: str | None
    intent: Literal["requirements", "policy", "select", "smalltalk"] | None
    requirements: dict[str, Any]
    requirements_version: int
    patch: dict[str, Any]
    missing_fields: list[str]
    conflicts: list[str]
    clarification: str | None
    start_search: bool
    search_id: str | None
    reply: str | None
    citations: list[dict]
    llm_trace: list[dict]
    today: str
    unresolved_places: list[str]


class RecoveryState(TypedDict, total=False):
    recovery_case_id: str
    journey_id: str
    trigger: dict
    options: list[dict]
    recommendation_text: str | None
    order: list[str]
    llm_trace: list[dict]
