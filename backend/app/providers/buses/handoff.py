"""Bus aggregator handoff links (§5.2). Home pages only until official search-URL patterns are verified
(D-009, Day-0 item). Real brands appear only as handoff destinations (D-003 #1)."""

from __future__ import annotations

from app.domain.enums import Mode, Provenance
from app.domain.models import LegOption, LegQuery
from app.providers.base import Capability, ProviderAdapter, SearchResult

AGGREGATORS = [
    {"title": "Search buses on redBus", "url": "https://www.redbus.in/"},
    {"title": "Search buses on AbhiBus", "url": "https://www.abhibus.com/"},
]


class BusHandoffAdapter(ProviderAdapter):
    id = "bus_handoff"
    mode = Mode.BUS
    display_name = "Bus aggregators (handoff)"
    capabilities = Capability.HANDOFF
    default_provenance = Provenance.HANDOFF

    def links(self, q: LegQuery | None = None) -> list[dict[str, str]]:
        return [dict(a) for a in AGGREGATORS]

    async def search(self, q: LegQuery) -> SearchResult:
        """No inventory: only handoff links for the leg."""
        return SearchResult(provenance=Provenance.HANDOFF, handoff_links=self.links(q))

    def handoff_url(self, option: LegOption) -> str | None:
        return AGGREGATORS[0]["url"]
