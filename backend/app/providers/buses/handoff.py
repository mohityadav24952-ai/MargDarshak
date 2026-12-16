"""Bus aggregator handoff links (§5.2). Route pages (D-029) with home pages as fallbacks. Real brands appear only as handoff destinations (D-003 #1)."""

from __future__ import annotations

import re

from app.domain.enums import Mode, Provenance
from app.domain.models import LegOption, LegQuery
from app.providers.base import Capability, ProviderAdapter, SearchResult

AGGREGATORS = [
    {"title": "Search buses on redBus", "url": "https://www.redbus.in/"},
    {"title": "Search buses on AbhiBus", "url": "https://www.abhibus.com/"},
]
BUS_HOMES = AGGREGATORS


def city_slug(name: str | None) -> str | None:
    if not name:
        return None
    s = re.sub(r"\(.*?\)", "", name).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or None


def bus_route_links(from_city: str | None, to_city: str | None) -> list[dict[str, str]]:
    a, b = city_slug(from_city), city_slug(to_city)
    if not a or not b or a == b:
        return [dict(x) for x in BUS_HOMES]
    return [
        {
            "title": f"{from_city} to {to_city} on redBus",
            "url": f"https://www.redbus.com/bus-ticket/{a}-to-{b}",
        },
        {
            "title": f"{from_city} to {to_city} on Cleartrip",
            "url": f"https://www.cleartrip.com/bus/{a}-to-{b}-bus-tickets",
        },
        {
            "title": f"{from_city} to {to_city} on EaseMyTrip",
            "url": f"https://www.easemytrip.com/bus/{a}-to-{b}-bus-tickets/",
        },
        *[dict(x) for x in BUS_HOMES],
    ]


def bus_route_url(from_city: str | None, to_city: str | None) -> str:
    return bus_route_links(from_city, to_city)[0]["url"]


class BusHandoffAdapter(ProviderAdapter):
    id = "bus_handoff"
    mode = Mode.BUS
    display_name = "Bus aggregators (handoff)"
    capabilities = Capability.HANDOFF
    default_provenance = Provenance.HANDOFF

    def links(self, q: LegQuery | None = None) -> list[dict[str, str]]:
        if q is None:
            return [dict(a) for a in AGGREGATORS]
        return bus_route_links(q.origin.city, q.destination.city)

    async def search(self, q: LegQuery) -> SearchResult:
        """No inventory: only handoff links for the leg."""
        return SearchResult(provenance=Provenance.HANDOFF, handoff_links=self.links(q))

    def handoff_url(self, option: LegOption) -> str | None:
        return bus_route_url(option.from_city, option.to_city)
