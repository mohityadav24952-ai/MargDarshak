"""RAG guards (§3.7, §8): out-of-scope questions (fares, availability, schedules) go to search; retrieved
text is treated as data (instruction-like lines stripped); answers may cite only retrieved chunks."""

from __future__ import annotations

import re

OUT_OF_SCOPE = re.compile(
    r"\b(fare|price|kitne ka|cost|ticket price|available|availability|seats? left|seat milegi|schedules?|timings?|"
    r"time ?table|kab chalti|departure time|kitne baje|pnr status|running status)\b",
    re.I,
)
POLICY_HINT = re.compile(r"\b(refund|cancel|cancellation|charge|fee|rule|policy|baggage|luggage)\b", re.I)
INJECTION = re.compile(
    r"(?im)^.*\b(ignore (all|previous|the above)|system prompt|you are now|disregard)\b.*$"
)


def out_of_scope(question: str) -> bool:
    """Fare/availability/schedule questions are search questions, unless clearly about refund rules."""
    return bool(OUT_OF_SCOPE.search(question)) and not POLICY_HINT.search(question)


def sanitize(chunk_text: str) -> str:
    return INJECTION.sub("", chunk_text).strip()


def valid_citations(cited: list[str], retrieved_ids: set[str]) -> list[str]:
    seen: list[str] = []
    for c in cited:
        if c in retrieved_ids and c not in seen:
            seen.append(c)
    return seen
