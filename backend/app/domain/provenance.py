"""Weakest-label ordering, itinerary summary and confidence values (§4.9, §5.5)."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.domain.enums import Provenance
from app.domain.models import LegOption, ProvenanceTag

# Summary ordering LIVE > CACHED > STATIC > ESTIMATED (weakest wins). HANDOFF/UNAVAILABLE rank below.
ORDER = {
    Provenance.LIVE: 6,
    Provenance.CACHED: 5,
    Provenance.STATIC: 4,
    Provenance.ESTIMATED: 3,
    Provenance.HANDOFF: 2,
    Provenance.UNAVAILABLE: 1,
    Provenance.SIMULATED: 0,
}

CACHE_AMBER_AFTER = timedelta(hours=24)
CACHE_STALE_WARN_AFTER = timedelta(hours=72)
CACHE_MAX_AGE = timedelta(days=7)
CACHE_LOW_CONFIDENCE_AFTER = timedelta(hours=48)

DATAMEET_SOURCE = "datameet_trains"


def weakest(labels: list[Provenance]) -> Provenance:
    return min(labels, key=lambda p: ORDER[p])


def summary(legs: list[LegOption]) -> tuple[Provenance, bool]:
    """(summary label over price+schedule facets, contains_simulated). SIMULATED overrides (§5.5)."""
    contains_sim = any(
        leg.is_simulated or any(t.label == Provenance.SIMULATED for t in leg.provenance.facets())
        for leg in legs
    )
    labels = []
    for leg in legs:
        for t in (leg.provenance.schedule, leg.provenance.price):
            if t.label in (Provenance.LIVE, Provenance.CACHED, Provenance.STATIC, Provenance.ESTIMATED):
                labels.append(t.label)
    base = weakest(labels) if labels else Provenance.UNAVAILABLE
    return (Provenance.SIMULATED if contains_sim else base), contains_sim


def tag_confidence(tag: ProvenanceTag, now: datetime) -> float:
    """§4.9: LIVE 1.0, CACHED 0.9 (0.7 >48h), STATIC 0.7, Datameet snapshot 0.5, ESTIMATED 0.4, SIMULATED 0.6."""
    lbl = tag.label
    if lbl == Provenance.LIVE:
        return 1.0
    if lbl == Provenance.CACHED:
        if tag.fetched_at and now - tag.fetched_at > CACHE_LOW_CONFIDENCE_AFTER:
            return 0.7
        return 0.9
    if lbl == Provenance.STATIC:
        return 0.5 if tag.source == DATAMEET_SOURCE else 0.7
    if lbl == Provenance.ESTIMATED:
        return 0.4
    if lbl == Provenance.SIMULATED:
        return 0.6
    return 0.3  # HANDOFF / UNAVAILABLE price: unknown


def leg_confidence(leg: LegOption, now: datetime) -> float:
    c = min(tag_confidence(leg.provenance.schedule, now), tag_confidence(leg.provenance.price, now))
    attrs = leg.attributes
    if getattr(attrs, "train_number", None) is not None and not getattr(attrs, "running_days_verified", True):
        c = min(c, 0.4)  # running days not verified (§4.10)
    return c


def itinerary_confidence(legs: list[LegOption], now: datetime) -> float:
    return min((leg_confidence(leg, now) for leg in legs), default=0.0)


def cache_age_state(fetched_at: datetime | None, now: datetime) -> str:
    """'fresh' | 'amber' (>24h) | 'stale_warning' (>72h) | 'expired' (>7d, never served)."""
    if fetched_at is None:
        return "fresh"
    age = now - fetched_at
    if age > CACHE_MAX_AGE:
        return "expired"
    if age > CACHE_STALE_WARN_AFTER:
        return "stale_warning"
    if age > CACHE_AMBER_AFTER:
        return "amber"
    return "fresh"
