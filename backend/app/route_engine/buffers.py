"""Connection buffers (§4.7). Product assumptions, not airline or railway rules (the UI says so).

| Arriving by → departing by       | Base                     | Extra                                   |
|----------------------------------|--------------------------|-----------------------------------------|
| Train → train, same station      | 45                       | +45 if inbound train runs > 12 h        |
| Train → train, different station | 60                       | + intra-city transfer                   |
| Bus → train                      | 90                       | + transfer                              |
| Bus → flight                     | 120 before dep. airport  | + transfer + 60 road-delay margin       |
| Train → flight                   | 120 before dep. airport  | + transfer + 30                         |
| Flight → any                     | 45 after arrival (60 w/ checked bags) | + transfer                 |
| Any → hotel                      | 0 (early arrival flagged, not pruned) |                            |
| Timetable-snapshot leg → flight  | +60 on top of the row above                                        |
Not in the blueprint table (D-008): flight → flight adds the 120-min airport rule after deplaning;
train → bus 30 + transfer; bus → bus 60 + transfer (road variance).
margin = gap − required; SAFE ≥ 60, TIGHT 0–59, infeasible < 0.
"""

from __future__ import annotations

from app.domain.enums import Mode, Provenance, RiskLevel
from app.domain.models import LegOption
from app.domain.provenance import DATAMEET_SOURCE

AIRPORT_BEFORE_DEP = 120
TIMETABLE_SNAPSHOT_EXTRA = 60
SAFE_MARGIN = 60


def _road(leg: LegOption) -> bool:
    return leg.mode == Mode.BUS


def is_timetable_snapshot(leg: LegOption) -> bool:
    t = leg.provenance.schedule
    return t.label == Provenance.STATIC and t.source == DATAMEET_SOURCE


def required_buffer(prev: LegOption, nxt: LegOption, transfer_min: int = 0, same_point: bool = False) -> int:
    """Minutes required between prev.arrive_at and nxt.depart_at (transfer time included)."""
    tr = 0 if same_point else transfer_min
    if nxt.mode in (Mode.HOTEL,):
        return 0
    pm, nm = prev.mode, nxt.mode
    if pm == Mode.FLIGHT:
        req = (60 if prev.checked_bags else 45) + tr
        if nm == Mode.FLIGHT:
            req += AIRPORT_BEFORE_DEP
    elif pm == Mode.TRAIN and nm == Mode.TRAIN:
        if same_point:
            req = 45 + (45 if prev.duration_min > 12 * 60 else 0)
        else:
            req = 60 + tr
    elif _road(prev) and nm == Mode.TRAIN:
        req = 90 + tr
    elif _road(prev) and nm == Mode.FLIGHT:
        req = AIRPORT_BEFORE_DEP + tr + 60
    elif pm == Mode.TRAIN and nm == Mode.FLIGHT:
        req = AIRPORT_BEFORE_DEP + tr + 30
    elif pm == Mode.TRAIN and _road(nxt):
        req = 30 + tr
    elif _road(prev) and _road(nxt):
        req = 60 + tr
    else:
        req = 60 + tr
    if nm == Mode.FLIGHT and is_timetable_snapshot(prev):
        req += TIMETABLE_SNAPSHOT_EXTRA
    return req


def risk_for_margin(margin_min: int) -> RiskLevel | None:
    """None = infeasible."""
    if margin_min < 0:
        return None
    return RiskLevel.SAFE if margin_min >= SAFE_MARGIN else RiskLevel.TIGHT
