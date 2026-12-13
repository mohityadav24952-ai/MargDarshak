"""Requirements: validation, missing fields, conflicts, strictness (§3.2, §9.4). Deterministic; no LLM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app import clock
from app.domain.models import RequirementsPatch, TripRequirements
from app.route_engine.timetable import IST

REQUIRED = ("origin_id", "destination_id", "depart_date", "passengers")
MAX_DAYS_AHEAD = 365


@dataclass
class Validation:
    missing_fields: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.missing_fields:
            return "collecting"
        if self.conflicts:
            return "conflict"
        return "ready"


def validate(
    req: TripRequirements, today: date | None = None, known_ids: set[str] | None = None
) -> Validation:
    """known_ids: location ids that exist (None skips the existence check, e.g. in pure tests)."""
    today = today or clock.today_ist()
    v = Validation()
    for f in REQUIRED:
        val = getattr(req, f)
        if val is None or (f == "passengers" and val.total == 0):
            v.missing_fields.append(f)
    if req.passengers and req.passengers.adults == 0 and req.passengers.children > 0:
        v.conflicts.append("CHILDREN_WITHOUT_ADULT")
    if req.passengers and req.passengers.total > 9:
        v.conflicts.append("TOO_MANY_PASSENGERS")
    if known_ids is not None:
        for f in ("origin_id", "destination_id"):
            val = getattr(req, f)
            if val and val not in known_ids:
                v.conflicts.append(f"UNKNOWN_{f.upper()}")
    if req.origin_id and req.origin_id == req.destination_id:
        v.conflicts.append("SAME_ORIGIN_DESTINATION")
    if req.depart_date:
        if req.depart_date < today:
            v.conflicts.append("DEPART_DATE_IN_PAST")
        elif req.depart_date > today + timedelta(days=MAX_DAYS_AHEAD):
            v.conflicts.append("DEPART_DATE_TOO_FAR")
        if req.return_date and req.return_date < req.depart_date:
            v.conflicts.append("RETURN_BEFORE_DEPART")
        if req.arrive_by and req.arrive_by < datetime.combine(
            req.depart_date, req.depart_window.from_, tzinfo=IST
        ):
            v.conflicts.append("ARRIVE_BY_BEFORE_DEPARTURE")
    if req.depart_window.to <= req.depart_window.from_:
        v.conflicts.append("EMPTY_DEPART_WINDOW")
    return v


def apply_patch(current: TripRequirements, patch: RequirementsPatch) -> TripRequirements:
    """Unset patch fields leave earlier answers untouched (§3.2). *_text fields are resolved by the planner."""
    data = current.model_dump(by_alias=True)
    for k, val in patch.model_dump(exclude_unset=True, by_alias=True).items():
        if k.endswith("_text") or val is None:
            continue
        data[k] = val
    return TripRequirements.model_validate(data)
