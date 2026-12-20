"""Cache-first flight search across Ignav and SerpApi within quotas (§5.4)."""

from __future__ import annotations

from datetime import datetime

from app import clock
from app.domain.enums import Provenance
from app.domain.models import LegOption, LegQuery
from app.domain.provenance import cache_age_state
from app.providers import quota as quota_mod
from app.providers.base import ProviderError, QuotaExhausted, SearchResult
from app.providers.cache import FLIGHT_TTL, IGNAV_LINK_TTL, cache_key
from app.providers.flights import ignav, serpapi
from app.providers.flights.common import spread_pick
from app.providers.stores import CacheStore, QuotaStore

MAX_AIRPORT_PAIRS = 4


class FlightSearch:
    allow_live = True  # False: cached prices only (demo scenario searches, D-042)

    def __init__(
        self,
        ign: ignav.IgnavAdapter,
        serp: serpapi.SerpApiFlightsAdapter,
        cache: CacheStore,
        quota: QuotaStore,
    ):
        self.ignav, self.serp, self.cache, self.quota = ign, serp, cache, quota
        self.normalizers = {"ignav": ignav.normalize, "serpapi_flights": serpapi.normalize}

    def _key(self, provider: str, q: LegQuery, o: str, d: str) -> str:
        return cache_key(provider, frm=o, to=d, date=q.date.isoformat(), pax=q.passengers)

    async def _cached(self, q: LegQuery, o: str, d: str) -> tuple[list[LegOption], datetime] | None:
        for prov in ("ignav", "serpapi_flights"):
            hit = await self.cache.get(self._key(prov, q, o, d))
            if hit and cache_age_state(hit[1], clock.now()) != "expired":
                return self.normalizers[prov](hit[0], q, Provenance.CACHED, hit[1]), hit[1]
        return None

    async def _live(self, adapter, q: LegQuery, o: str, d: str) -> list[LegOption]:
        raw = await adapter.fetch(q, o, d)
        now = clock.now()
        await self.cache.put(
            self._key(adapter.id, q, o, d),
            adapter.id,
            {"from": o, "to": d, "date": q.date.isoformat(), "pax": q.passengers},
            raw,
            now,
            now + FLIGHT_TTL,
        )
        return self.normalizers[adapter.id](raw, q, Provenance.LIVE, now)

    async def search(self, q: LegQuery) -> SearchResult:
        pairs = [(o, d) for o in q.origin_codes for d in q.destination_codes if o != d][:MAX_AIRPORT_PAIRS]
        options: list[LegOption] = []
        notes: list[str] = []
        labels: set[Provenance] = set()
        oldest: datetime | None = None
        for o, d in pairs:
            cached = await self._cached(q, o, d)
            if cached:
                options += cached[0]
                labels.add(Provenance.CACHED)
                oldest = cached[1] if oldest is None else min(oldest, cached[1])
                continue
            got = None
            if not self.allow_live:
                notes.append("demo scenario: cached prices only")
                continue
            for adapter in (self.ignav, self.serp):
                if not adapter.configured():
                    continue
                if not await quota_mod.consume(self.quota, adapter.id):
                    notes.append(f"{adapter.display_name} quota reached")
                    continue
                try:
                    got = await self._live(adapter, q, o, d)
                    labels.add(Provenance.LIVE)
                    break
                except ProviderError as e:
                    notes.append(f"{adapter.display_name} unavailable ({type(e).__name__})")
            if got is not None:
                options += got
        if not options:
            note = "; ".join(dict.fromkeys(notes)) or "no live flight source configured and no cached prices"
            if any("quota" in n for n in notes):
                note = "live flight quota reached; no cached prices for this route"
            return SearchResult(provenance=Provenance.UNAVAILABLE, note=note)
        note = None
        if Provenance.CACHED in labels and any("quota" in n for n in notes):
            note = "live flight quota reached; showing cached prices"
        elif oldest and cache_age_state(oldest, clock.now()) in ("amber", "stale_warning"):
            note = "cached prices; may have changed"
        label = Provenance.LIVE if labels == {Provenance.LIVE} else Provenance.CACHED
        return SearchResult(real_options=spread_pick(options), provenance=label, fetched_at=oldest, note=note)

    async def booking_links(self, ignav_id: str) -> list[dict]:
        """Ignav booking links: billable, so cache-first (6 h) and counted against the Ignav quota."""
        key = cache_key("ignav_links", ignav_id=ignav_id)
        hit = await self.cache.get(key)
        if hit and clock.now() - hit[1] <= IGNAV_LINK_TTL:
            return hit[0]["links"]
        if not await quota_mod.consume(self.quota, "ignav"):
            raise QuotaExhausted("ignav booking-link quota reached")
        links = await self.ignav.booking_links(ignav_id)
        now = clock.now()
        await self.cache.put(
            key, "ignav", {"ignav_id": ignav_id}, {"links": links}, now, now + IGNAV_LINK_TTL
        )
        return links
