"""Read-only tools for questions about the results shown (D-022).

Every tool reads data the current search session owns (its latest completed run and options) or public reference
data (places, policy passages). No tool writes, books, cancels or changes requirements; the tool loop cannot
change booking state (CLAUDE.md rule 4). Tool results carry the stored provenance labels unchanged and contain no
traveller data (search results hold none). Arguments come from the model, so each is validated; a bad call gets
an error result, never an exception.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models import SearchSession
from app.domain.money import whole_rupees
from app.security.pii import scrub

IST = ZoneInfo("Asia/Kolkata")
MAX_OPTIONS = 8


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


TOOL_SPECS: list[dict[str, Any]] = [
    _fn(
        "get_search_results",
        "List the ranked route options of the user's latest search: option number, label, price range in "
        "rupees, duration, changes, risk, departure/arrival (IST), modes and data-source labels.",
        {},
        [],
    ),
    _fn(
        "get_option_detail",
        "Full detail of one option from get_search_results: each leg (mode, service, from/to, times IST, "
        "duration, price range, data-source label) and each connection's spare time and risk.",
        {"option_number": {"type": "integer", "description": "1-based number from get_search_results"}},
        ["option_number"],
    ),
    _fn(
        "search_policies",
        "Search refund, cancellation, baggage and class rules. Returns short passages with their source.",
        {"query": {"type": "string", "description": "What to look up, in a few words"}},
        ["query"],
    ),
    _fn(
        "lookup_location",
        "Check whether a place is in MargDarshak's list of cities, and its id.",
        {"name": {"type": "string"}},
        ["name"],
    ),
]


class _OptionArgs(BaseModel):
    option_number: int = Field(ge=1, le=MAX_OPTIONS)


class _QueryArgs(BaseModel):
    query: str = Field(min_length=2, max_length=200)


class _NameArgs(BaseModel):
    name: str = Field(min_length=2, max_length=80)


def _rupees(min_minor: int | None, max_minor: int | None) -> str | None:
    if min_minor is None:
        return None
    lo, hi = whole_rupees(min_minor), whole_rupees(max_minor if max_minor is not None else min_minor)
    return f"₹{lo:,}" if lo == hi else f"₹{lo:,}–₹{hi:,}"


def _when(t: datetime | None) -> str | None:
    return t.astimezone(IST).strftime("%a %d %b %H:%M") if t else None


def _dur(minutes: int | None) -> str | None:
    if minutes is None:
        return None
    return f"{minutes // 60} h {minutes % 60} min"


@dataclass
class ResultsContext:
    """Session-scoped data for the tools. `options` is loaded once per turn (latest completed run)."""

    db: AsyncSession
    ss: SearchSession
    city_names: dict[str, str]
    lookup: Any  # name -> city id | None
    retrieve: Any  # async (question) -> (passages, used_vectors)
    options: list[Any] = field(default_factory=list)  # OptionOut
    calls: list[str] = field(default_factory=list)

    def _city(self, cid: str | None) -> str | None:
        return self.city_names.get(cid or "", cid)

    def summary(self) -> list[dict[str, Any]]:
        out = []
        for n, o in enumerate(self.options[:MAX_OPTIONS], start=1):
            out.append(
                {
                    "option": n,
                    "label": o.label,
                    "price": _rupees(o.cost.min_minor, o.cost.max_minor),
                    "duration": _dur(o.duration_min),
                    "changes": o.transfers,
                    "risk": o.risk_level,
                    "departs": _when(o.depart_at),
                    "arrives": _when(o.arrive_at),
                    "modes": [leg.mode for leg in o.legs],
                    "route": [self._city(o.legs[0].from_city)] + [self._city(leg.to_city) for leg in o.legs]
                    if o.legs
                    else [],
                    "data_sources": o.provenance_summary,
                    "simulated": o.contains_simulated,
                    "reasons": [r.get("code") for r in (o.reasons or [])][:4],
                }
            )
        return out

    def detail(self, number: int) -> dict[str, Any]:
        if number > len(self.options):
            return {"error": f"there are only {len(self.options)} options"}
        o = self.options[number - 1]
        legs = [
            {
                "leg": leg.seq,
                "mode": leg.mode,
                "service": leg.service_name,
                "summary": leg.summary,
                "from": self._city(leg.from_city),
                "to": self._city(leg.to_city),
                "departs": _when(leg.depart_at),
                "arrives": _when(leg.arrive_at),
                "duration": _dur(leg.duration_min),
                "price": _rupees(leg.price.min_minor, leg.price.max_minor) if leg.price else None,
                "price_source": str(leg.provenance.price.label),
                "times_source": str(leg.provenance.schedule.label),
                "simulated": leg.is_simulated,
                "booking": leg.booking_mode,
            }
            for leg in o.legs
        ]
        connections = [
            {k: v for k, v in c.model_dump(mode="json").items() if v is not None} for c in o.connections
        ]
        return {"option": number, **self.summary()[number - 1], "legs": legs, "connections": connections}

    async def execute(self, name: str, arguments: str) -> dict[str, Any]:
        self.calls.append(name)
        try:
            args = json.loads(arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments must be an object")
            if name == "get_search_results":
                if not self.options:
                    return {"options": [], "note": "no completed search results yet"}
                return {"options": self.summary(), "is_demo": self.ss.is_demo}
            if name == "get_option_detail":
                return self.detail(_OptionArgs.model_validate(args).option_number)
            if name == "search_policies":
                q = scrub(_QueryArgs.model_validate(args).query).text
                passages, _ = await self.retrieve(q)
                return {
                    "passages": [
                        {"id": p.id, "source": p.title, "heading": p.heading_path, "text": p.content[:500]}
                        for p in passages[:3]
                    ]
                }
            if name == "lookup_location":
                cid = self.lookup(_NameArgs.model_validate(args).name)
                return {"found": bool(cid), "id": cid, "name": self.city_names.get(cid or "")}
        except (ValueError, ValidationError) as e:
            return {"error": f"invalid arguments: {type(e).__name__}"}
        return {"error": f"unknown tool {name!r}"}


def facts_text(result: dict[str, Any]) -> str:
    """Everything the tools returned, flattened, for the grounding check."""
    return json.dumps(result, default=str, ensure_ascii=False)
