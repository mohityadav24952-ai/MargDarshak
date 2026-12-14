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


# ---- time-band check (D-022) ----------------------------------------------------------------------------
# Refund rules are banded by time before departure ("more than 48 hours", "between 12 hours and 4 hours",
# "less than 4 hours"). An LLM picking the wrong band gives a confidently wrong refund, so a generated answer is
# accepted only if a cited passage's band contains the time the question states.

_Q_TIME = re.compile(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|ghante|ghanta|ghante|h|days?|din)\b", re.I)
_MORE = re.compile(r"more than (\d+) hours", re.I)
_LESS = re.compile(r"less than (\d+) hours", re.I)
_BETWEEN = re.compile(r"between (\d+)(?: hours?)? and (\d+) hours", re.I)


def question_hours(question: str) -> float | None:
    m = _Q_TIME.search(question)
    if not m:
        return None
    n = float(m.group(1))
    return n * 24 if m.group(2).lower().startswith(("day", "din")) else n


def band(heading: str) -> tuple[float, float] | None:
    if m := _BETWEEN.search(heading):
        a, b = sorted((float(m.group(1)), float(m.group(2))))
        return a, b
    if m := _MORE.search(heading):
        return float(m.group(1)), float("inf")
    if m := _LESS.search(heading):
        return 0.0, float(m.group(1))
    return None


def band_matches(hours: float, heading: str) -> bool | None:
    """True/False if the heading has a time band, None if it has none."""
    b = band(heading)
    return None if b is None else b[0] <= hours <= b[1]


def bands_consistent(question: str, cited_headings: list[str]) -> bool:
    """False only when the question states a time and every banded cited passage excludes it."""
    h = question_hours(question)
    if h is None:
        return True
    checks = [r for r in (band_matches(h, x) for x in cited_headings) if r is not None]
    return not checks or any(checks)


def answer_band_ok(question: str, answer: str) -> bool:
    """The answer's first sentence names the band it applied (rag_answer prompt); it must contain the time."""
    h = question_hours(question)
    first = re.split(r"(?<=[.:;!?])\s", answer.strip(), maxsplit=1)[0]
    ok = None if h is None else band_matches(h, first)
    return ok is not False


def band_first(question: str, headings: list[str]) -> list[int]:
    """Indices ordered so passages whose band contains the question's time come first (stable otherwise)."""
    h = question_hours(question)
    if h is None:
        return list(range(len(headings)))
    return sorted(range(len(headings)), key=lambda i: 0 if band_matches(h, headings[i]) else 1)
