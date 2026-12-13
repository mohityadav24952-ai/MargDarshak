"""PII scrubbing (§8, rule 8): user text is scrubbed before it is stored for the LLM, routed to an LLM,
embedded or logged. Replaces with typed placeholders so extraction still works ("call me at [PHONE]").

Covers: emails, Indian mobile/landline numbers (+91 / 0 prefixes), Aadhaar (12 digits, optional spaces),
PAN, passport numbers, card-like 13–19 digit sequences, UPI IDs, and self-introduced names
("my name is …", "mera naam … hai", "I am Mr …"). Known traveller names (from journey_travellers) are
replaced exactly, case-insensitively. Train numbers (5 digits), PNRs are not treated as personal data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UPI = re.compile(r"\b[A-Za-z0-9._-]{2,}@(?:ok)?[A-Za-z]{2,}\b")
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
AADHAAR = re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b")
PHONE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0091[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
LANDLINE = re.compile(r"(?<!\d)0\d{2,4}[\s-]\d{6,8}(?!\d)")
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
PASSPORT = re.compile(r"\b[A-PR-WY][1-9]\d\s?\d{4}[1-9]\b")
NAME_INTRO = re.compile(
    r"\b((?i:my name is|my name's|this is|i am|i'm|mera naam|naam))\s+((?i:mr|mrs|ms|dr|shri|smt)\.?\s+)?"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})(?=\s+hai\b|[\s,.!?]|$)"
)
NOT_NAMES = {
    "Travelling",
    "Traveling",
    "Going",
    "Looking",
    "Flying",
    "From",
    "In",
    "At",
    "On",
    "Planning",
    "Free",
    "Delhi",
    "Mumbai",
    "Bengaluru",
    "Bangalore",
    "Dehradun",
    "Goa",
    "Chennai",
    "Kolkata",
    "Hyderabad",
    "Pune",
    "Jaipur",
    "Lucknow",
    "Haridwar",
    "Rishikesh",
}


@dataclass
class Scrubbed:
    text: str
    found: dict[str, int] = field(default_factory=dict)

    @property
    def had_pii(self) -> bool:
        return bool(self.found)


def _sub(pattern: re.Pattern, tag: str, text: str, found: dict[str, int]) -> str:
    def repl(m: re.Match) -> str:
        found[tag] = found.get(tag, 0) + 1
        return f"[{tag}]"

    return pattern.sub(repl, text)


def scrub(text: str, known_names: list[str] | None = None) -> Scrubbed:
    found: dict[str, int] = {}
    t = text
    for name in sorted(
        {n.strip() for n in known_names or [] if n and len(n.strip()) >= 2}, key=len, reverse=True
    ):
        t = _sub(re.compile(re.escape(name), re.I), "NAME", t, found)
    t = _sub(EMAIL, "EMAIL", t, found)
    t = _sub(UPI, "UPI", t, found)
    t = _sub(AADHAAR, "ID_NUMBER", t, found)
    t = _sub(CARD, "CARD", t, found)
    t = _sub(PHONE, "PHONE", t, found)
    t = _sub(LANDLINE, "PHONE", t, found)
    t = _sub(PAN, "ID_NUMBER", t, found)
    t = _sub(PASSPORT, "ID_NUMBER", t, found)

    def name_repl(m: re.Match) -> str:
        if m.group(3).split()[0] in NOT_NAMES:
            return m.group(0)
        found["NAME"] = found.get("NAME", 0) + 1
        return f"{m.group(1)} [NAME]"

    t = NAME_INTRO.sub(name_repl, t)
    return Scrubbed(t, found)


def scrub_mapping(
    d: dict, keys: tuple[str, ...] = ("full_name", "name", "phone", "email", "id_number")
) -> dict:
    """Drop personal fields from a dict (log/analytics safety)."""
    return {k: ("[REDACTED]" if k in keys else v) for k, v in d.items()}
