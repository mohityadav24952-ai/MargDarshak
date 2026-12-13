"""Facet computation and filtering for leg alternatives (§4.13).

A facet appears only if at least one option has a known value; values with zero options never appear.
Mixed coaches match every seat type they contain. Berth facet only when sleepers exist.
Filter logic: OR within a field, AND across fields.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.domain.models import BusAttributes, LegOption

FACET_FIELDS = [
    "ac",
    "seat_types",
    "berth_types",
    "layout",
    "coach_make",
    "multi_axle",
    "class_tier",
    "operator_id",
]
MULTI = {"seat_types", "berth_types"}


def _values(attrs: BusAttributes, field: str) -> list[Any]:
    a = getattr(attrs, field)
    if a.value is None:
        return []
    return list(a.value) if field in MULTI else [a.value]


def compute(options: list[LegOption]) -> list[dict]:
    bus = [o for o in options if isinstance(o.attributes, BusAttributes)]
    has_sleeper = any("sleeper" in _values(o.attributes, "seat_types") for o in bus)
    out = []
    for field in FACET_FIELDS:
        if field == "berth_types" and not has_sleeper:
            continue
        counts: Counter = Counter()
        labels: dict[Any, str] = {}
        for o in bus:
            for v in set(_values(o.attributes, field)):
                counts[v] += 1
                if field == "operator_id" and o.attributes.operator_name.value:
                    labels[v] = o.attributes.operator_name.value
        if not counts:
            continue
        values = []
        for v, c in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))):
            entry = {"value": v, "count": c}
            if v in labels:
                entry["label"] = labels[v]
            values.append(entry)
        out.append({"field": field, "values": values})
    return out


def parse_filters(raw: str | None) -> dict[str, set[str]]:
    """'ac:true;seat_types:sleeper,seater' → {'ac': {'true'}, 'seat_types': {'sleeper','seater'}}."""
    out: dict[str, set[str]] = {}
    if not raw:
        return out
    for part in raw.split(";"):
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        k = k.strip()
        if k in FACET_FIELDS:
            out[k] = {x.strip().lower() for x in v.split(",") if x.strip()}
    return out


def matches(o: LegOption, filters: dict[str, set[str]]) -> bool:
    if not filters:
        return True
    if not isinstance(o.attributes, BusAttributes):
        return False
    for field, wanted in filters.items():
        vals = {str(v).lower() for v in _values(o.attributes, field)}
        if not vals & wanted:
            return False
    return True


def apply(options: list[LegOption], filters: dict[str, set[str]]) -> list[LegOption]:
    return [o for o in options if matches(o, filters)]
