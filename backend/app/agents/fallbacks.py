"""Deterministic fallbacks used when every LLM is unavailable (§3.6 last paragraph) and as validators.

- keyword intent classification
- regex/lexicon requirement extraction for English and Hinglish ("kal", "parso", "agle shukravar",
  "8k ke andar", "2 log", "Delhi se Mumbai")
- template clarifications and result explanations built only from system facts
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

POLICY_WORDS = (
    "refund",
    "cancel",
    "cancellation",
    "baggage",
    "luggage",
    "policy",
    "tatkal",
    "rac",
    "waitlist",
    "waiting list",
    "chart",
    "tdr",
    "class",
    "3ac",
    "2ac",
    "sleeper",
    "check-in",
    "checkin",
    "kitna wapas",
)
SELECT_WORDS = (
    "option",
    "route",
    "pehla",
    "doosra",
    "first one",
    "second one",
    "why is",
    "compare",
    "slower",
    "cheaper one",
)
SMALLTALK = ("hi", "hello", "hey", "namaste", "thanks", "thank you", "shukriya", "dhanyavad")

WEEKDAYS = {
    "monday": 0,
    "somvar": 0,
    "tuesday": 1,
    "mangalvar": 1,
    "wednesday": 2,
    "budhvar": 2,
    "thursday": 3,
    "guruvar": 3,
    "brihaspativar": 3,
    "friday": 4,
    "shukravar": 4,
    "saturday": 5,
    "shanivar": 5,
    "sunday": 6,
    "ravivar": 6,
    "itvaar": 6,
    "itwar": 6,
}
MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1
    )
}


def classify_intent(text: str) -> str:
    t = text.lower().strip()
    if any(w in t for w in POLICY_WORDS) and not re.search(r"\b(se|from)\b.+\b(to|tak)\b", t):
        return "policy"
    if any(w in t for w in SELECT_WORDS):
        return "select"
    if t.strip("!. ") in SMALLTALK:
        return "smalltalk"
    return "requirements"


def _resolve_date(t: str, today: date) -> date | None:
    if re.search(r"\b(parso|parson|day after tomorrow)\b", t):
        return today + timedelta(days=2)
    if re.search(r"\b(kal|tomorrow)\b", t):
        return today + timedelta(days=1)
    if re.search(r"\b(aaj|today|tonight)\b", t):
        return today
    m = re.search(r"\b(agle|next|is|this|coming)?\s*(" + "|".join(WEEKDAYS) + r")\b", t)
    if m:  # the next occurrence (1–7 days ahead); "agle shukravar" = the coming Friday
        delta = (WEEKDAYS[m.group(2)] - today.weekday()) % 7 or 7
        return today + timedelta(days=delta)
    m = re.search(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(" + "|".join(MONTHS) + r")[a-z]*\b", t) or None
    if m:
        d, mo = int(m.group(1)), MONTHS[m.group(2)]
        y = today.year if (mo, d) >= (today.month, today.day) else today.year + 1
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?\b", t)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else today.year
        y = y + 2000 if y < 100 else y
        try:
            out = date(y, mo, d)
            return out if m.group(3) or out >= today else date(y + 1, mo, d)
        except ValueError:
            return None
    return None


def _budget(t: str) -> int | None:
    m = re.search(
        r"(?:under|below|within|max|budget|upto|up to|₹|rs\.?|inr)\s*₹?\s*(\d+(?:\.\d+)?)\s*(k|thousand|hazaar|hazar)?",
        t,
    ) or re.search(
        r"(\d+(?:\.\d+)?)\s*(k|thousand|hazaar|hazar)?\s*(?:ke andar|tak|se kam|budget|rupees|rs)\b", t
    )
    if not m:
        return None
    v = float(m.group(1)) * (1000 if m.group(2) else 1)
    return int(v * 100) if v >= 100 else None


def _pax(t: str) -> dict | None:
    m = re.search(r"\b(\d)\s*(?:adults?|people|persons?|log|logon|travellers?|passengers?|jan)\b", t)
    kids = re.search(r"\b(\d)\s*(?:kids?|children|child|bachche|bacche|bachhe)\b", t)
    if m or kids:
        return {"adults": int(m.group(1)) if m else 1, "children": int(kids.group(1)) if kids else 0}
    if re.search(r"\b(alone|akela|akele|solo|just me|sirf main)\b", t):
        return {"adults": 1, "children": 0}
    return None


def _place(phrase: str, lookup) -> str | None:
    """Full phrase first, then its trailing words ("mujhe dehradun" → "dehradun", "new delhi")."""
    words = phrase.strip(" .").split()
    for k in range(len(words)):
        hit = lookup(" ".join(words[k:]))
        if hit:
            return hit
    return None


def extract(text: str, today: date, place_lookup) -> dict[str, Any]:
    """RequirementsPatch from text; place_lookup(name) -> location id | None. Only fields found are set."""
    t = " ".join(text.lower().split())
    patch: dict[str, Any] = {}
    m = (
        re.search(
            r"\bfrom\s+([a-z .]+?)\s+to\s+([a-z .]+?)(?=\s+(?:on|by|kal|parso|tomorrow|next|agle|under|for|with|in|\d)|[,.!?]|$)",
            t,
        )
        or re.search(
            r"\b([a-z .]+?)\s+se\s+([a-z .]+?)(?=\s+(?:tak|jana|jaana|jaana hai|jana hai|kal|parso|agle|on|ke|\d)|[,.!?]|$)",
            t,
        )
        or re.search(r"\b([a-z.]+)\s+to\s+([a-z.]+)\b", t)
    )
    if m:
        o, d = _place(m.group(1), place_lookup), _place(m.group(2), place_lookup)
        if o:
            patch["origin_id"] = o
        if d:
            patch["destination_id"] = d
    dd = _resolve_date(t, today)
    if dd:
        patch["depart_date"] = dd.isoformat()
    b = _budget(t)
    if b:
        patch["budget_max_minor"] = b
    p = _pax(t)
    if p:
        patch["passengers"] = p
    modes = [
        mo
        for mo, words in (
            ("FLIGHT", ("flight", "fly", "plane", "hawai")),
            ("TRAIN", ("train", "rail")),
            ("BUS", ("bus",)),
        )
        if any(re.search(rf"\b{w}", t) for w in words)
    ]
    if modes and re.search(r"\b(only|sirf|just)\b", t):
        patch["modes"] = modes
    if re.search(r"\b(cheap|cheapest|sasta|saste|budget)\b", t):
        patch["comfort"] = "budget"
    elif re.search(r"\b(comfortable|comfort|aaram)\b", t):
        patch["comfort"] = "comfort"
    return patch


FIELD_QUESTIONS = {
    "origin_id": "Where are you starting from?",
    "destination_id": "Where do you want to go?",
    "depart_date": "Which date do you want to travel?",
    "passengers": "How many people are travelling?",
}
CONFLICT_TEXT = {
    "SAME_ORIGIN_DESTINATION": "the start and destination are the same place",
    "DEPART_DATE_IN_PAST": "the travel date is in the past",
    "DEPART_DATE_TOO_FAR": "the travel date is more than a year away",
    "RETURN_BEFORE_DEPART": "the return date is before the outbound date",
    "ARRIVE_BY_BEFORE_DEPARTURE": "the arrive-by time is before you leave",
    "CHILDREN_WITHOUT_ADULT": "children need at least one adult",
}


def clarification(missing: list[str], conflicts: list[str]) -> str:
    if conflicts:
        return (
            "Please check: "
            + "; ".join(CONFLICT_TEXT.get(c, c.replace("_", " ").lower()) for c in conflicts)
            + "."
        )
    if missing:
        return FIELD_QUESTIONS.get(missing[0], f"Please tell me your {missing[0].replace('_', ' ')}.")
    return "Anything else I should know?"


def explain(options: list[dict]) -> str:
    """Template explanation from stored labels/metrics only."""
    if not options:
        return "I couldn't find a route for these details. Try another date, allow more modes or relax the budget."
    top = options[0]
    parts = [f"I found {len(options)} route{'s' if len(options) != 1 else ''}."]
    parts.append(
        f"The recommended one takes {top['duration_min'] // 60} h {top['duration_min'] % 60} min with "
        f"{top['transfers']} change{'s' if top['transfers'] != 1 else ''}."
    )
    cheap = next((o for o in options if o.get("label") == "cheapest"), None)
    if cheap and cheap is not top:
        parts.append("There is also a cheaper option if you can accept a longer trip.")
    if any(o.get("contains_simulated") for o in options):
        parts.append("Routes marked Simulation use demo inventory.")
    return " ".join(parts)
