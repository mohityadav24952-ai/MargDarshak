"""Resolve place names from text to location ids using reference data (no LLM, no network)."""

from __future__ import annotations

import re

from app.route_engine.engine import RefData

ALIASES = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "gurgaon": "gurugram",
    "new delhi": "delhi",
    "dilli": "delhi",
    "banaras": "varanasi",
    "benares": "varanasi",
    "trivandrum": "thiruvananthapuram",
    "cochin": "kochi",
    "poona": "pune",
    "mysore": "mysuru",
    "vizag": "visakhapatnam",
    "allahabad": "prayagraj",
    "pondicherry": "puducherry",
    "ddn": "dehradun",
}


def make_lookup(ref: RefData):
    by_name: dict[str, str] = {}
    for c in ref.cities.values():
        by_name[c.name.lower()] = c.id
        by_name[c.id.split(":", 1)[-1].replace("-", " ")] = c.id
    codes: dict[str, str] = {}
    for city_id, pts in ref.points.items():
        for p in pts:
            if p.code:
                codes[p.code.lower()] = city_id

    def lookup(name: str) -> str | None:
        n = re.sub(r"[^a-z ]", "", name.lower()).strip()
        if not n:
            return None
        n = ALIASES.get(n, n)
        return by_name.get(n) or codes.get(n)

    return lookup
