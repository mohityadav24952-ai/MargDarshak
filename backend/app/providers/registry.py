"""Provider registration, Demo isolation and the providers-table mirror (§5.3).

for_search(mode, is_demo) returns real searchers always and constructs simulated adapters only when
is_demo=True, so in Live Mode no simulated adapter exists for the request. Booking routing
(for_booking) arrives in P3 together with sim_supplier.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from app.domain.enums import Mode
from app.providers.base import ProviderAdapter, SearchResult
from app.providers.buses.handoff import BusHandoffAdapter
from app.providers.buses.road_estimate import RoadEstimateAdapter
from app.providers.flights.ignav import IgnavAdapter
from app.providers.flights.search import FlightSearch
from app.providers.flights.serpapi import SerpApiFlightsAdapter
from app.providers.simulated.bus_inventory import SimBusAdapter
from app.providers.simulated.ledger import LedgerReader
from app.providers.stores import CacheStore, QuotaStore
from app.providers.trains.datameet import DatameetTrainsAdapter, TimetableStore


class Searcher:
    """Anything with `async search(LegQuery) -> SearchResult` and an id (adapters and FlightSearch)."""

    id: str

    async def search(self, q) -> SearchResult: ...


@dataclass
class Registry:
    cache: CacheStore
    quota: QuotaStore
    timetable: TimetableStore
    ledger: LedgerReader
    real: dict[str, ProviderAdapter] = field(default_factory=dict)
    sim_factories: dict[str, Callable[[], ProviderAdapter]] = field(default_factory=dict)

    def __post_init__(self):
        for a in (
            IgnavAdapter(),
            SerpApiFlightsAdapter(),
            DatameetTrainsAdapter(self.timetable),
            RoadEstimateAdapter(),
            BusHandoffAdapter(),
        ):
            self.real[a.id] = a
        self.flight_search = FlightSearch(
            self.real["ignav"], self.real["serpapi_flights"], self.cache, self.quota
        )
        self.flight_search.id = "flights"
        self.sim_factories["sim_bus"] = lambda: SimBusAdapter(self.ledger)

    def for_search(self, mode: Mode, is_demo: bool) -> list:
        if mode == Mode.FLIGHT:
            return [self.flight_search]
        if mode == Mode.TRAIN:
            return [self.real["datameet_trains"]]
        if mode == Mode.BUS:
            out: list = [self.real["road_estimate"], self.real["bus_handoff"]]
            if is_demo:
                out.append(self.sim_factories["sim_bus"]())
            return out
        return []

    def mirror_rows(self) -> list[dict]:
        """Rows for the providers table: every adapter class, real and simulated (none constructed)."""
        classes = [type(a) for a in self.real.values()] + [SimBusAdapter]
        return [
            {
                "id": c.id,
                "mode": str(c.mode),
                "display_name": c.display_name or c.id,
                "capabilities": c.capabilities.names(),
                "is_simulated": c.is_simulated,
                "attribution": c.attribution,
            }
            for c in classes
        ]


_registry: Registry | None = None


def get_registry() -> Registry:
    global _registry
    if _registry is None:
        _registry = default_registry()
    return _registry


def set_registry(r: Registry | None) -> None:
    global _registry
    _registry = r


def default_registry() -> Registry:
    from app.providers.cache import DbCache
    from app.providers.quota import DbQuota
    from app.providers.simulated.ledger import DbLedger
    from app.providers.trains.datameet import DbTimetable

    return Registry(cache=DbCache(), quota=DbQuota(), timetable=DbTimetable(), ledger=DbLedger())


async def sync_providers_mirror(registry: Registry | None = None) -> None:
    """Upsert the providers table from code (§5.3); run at startup and by seed_demo.py."""
    from sqlalchemy.dialects.postgresql import insert

    from app import clock
    from app.db import session_scope
    from app.db_models import Provider

    registry = registry or get_registry()
    async with session_scope() as db:
        for row in registry.mirror_rows():
            stmt = insert(Provider).values(**row, enabled=True, updated_at=clock.now())
            await db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["id"],
                    set_={k: stmt.excluded[k] for k in (*row.keys(), "updated_at") if k != "id"},
                )
            )
