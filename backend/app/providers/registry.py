"""Provider registration, Demo isolation and the providers-table mirror (§5.3).

for_search(mode, is_demo) returns real searchers always and constructs simulated adapters only when
is_demo=True, so in Live Mode no simulated adapter exists for the request. for_booking(...) returns the
executor of a leg: a simulated adapter only for demo legs (DemoIsolationError otherwise), None for handoff.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from app.domain.enums import Mode
from app.providers.base import CapabilityNotSupported, DemoIsolationError, ProviderAdapter, SearchResult
from app.providers.buses.handoff import BusHandoffAdapter
from app.providers.buses.road_estimate import RoadEstimateAdapter
from app.providers.flights.ignav import IgnavAdapter
from app.providers.flights.search import FlightSearch
from app.providers.flights.serpapi import SerpApiFlightsAdapter
from app.providers.hotels.osm import HotelStore, MemoryHotels, OsmHotelsAdapter
from app.providers.hotels.serpapi_hotels import SerpApiHotelsAdapter
from app.providers.hotels.stay_handoff import StayHandoffAdapter
from app.providers.simulated.bus_inventory import SimBusAdapter
from app.providers.simulated.faults import FaultStore, NoFaults
from app.providers.simulated.hotel_rooms import SimRoomsAdapter
from app.providers.simulated.ledger import Ledger
from app.providers.simulated.supplier import SimulatedSupplier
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
    ledger: Ledger
    faults: FaultStore = field(default_factory=NoFaults)
    hotels: HotelStore = field(default_factory=lambda: MemoryHotels([]))
    real: dict[str, ProviderAdapter] = field(default_factory=dict)
    sim_factories: dict[str, Callable[[], ProviderAdapter]] = field(default_factory=dict)

    def __post_init__(self):
        for a in (
            IgnavAdapter(),
            SerpApiFlightsAdapter(),
            DatameetTrainsAdapter(self.timetable),
            RoadEstimateAdapter(),
            BusHandoffAdapter(),
            OsmHotelsAdapter(self.hotels),
            StayHandoffAdapter(),
            SerpApiHotelsAdapter(),
        ):
            self.real[a.id] = a
        self.flight_search = FlightSearch(
            self.real["ignav"], self.real["serpapi_flights"], self.cache, self.quota
        )
        self.flight_search.id = "flights"
        self.sim_factories["sim_bus"] = lambda: SimBusAdapter(self.ledger, self.faults)
        self.sim_factories["sim_rooms"] = lambda: SimRoomsAdapter(self.ledger, self.faults)
        self.sim_factories["sim_supplier"] = lambda: SimulatedSupplier(self.ledger, self.faults)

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

    def sim(self, provider_id: str, is_demo: bool) -> ProviderAdapter:
        """Construct a simulated adapter; refuses outside Demo Mode (§5.3)."""
        if not is_demo:
            raise DemoIsolationError(f"{provider_id} is not available in Live Mode")
        return self.sim_factories[provider_id]()

    def for_booking(
        self, *, booking_mode: str, offer_provider_id: str, is_demo: bool
    ) -> ProviderAdapter | None:
        """Executor for a leg (§5.3): simulated only for demo legs; None = handoff (user books on the site)."""
        if booking_mode == "SIMULATED":
            if offer_provider_id in ("sim_bus", "sim_rooms"):
                return self.sim(offer_provider_id, is_demo)
            return self.sim("sim_supplier", is_demo)
        if booking_mode in ("HANDOFF", "NONE"):
            return None
        raise CapabilityNotSupported(f"booking mode {booking_mode} has no executor configured")

    def mirror_rows(self) -> list[dict]:
        """Rows for the providers table: every adapter class, real and simulated (none constructed)."""
        classes = [type(a) for a in self.real.values()] + [SimBusAdapter, SimRoomsAdapter, SimulatedSupplier]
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
    from app.providers.hotels.osm import DbHotels
    from app.providers.quota import DbQuota
    from app.providers.simulated.faults import DbFaults
    from app.providers.simulated.ledger import DbLedger
    from app.providers.trains.datameet import DbTimetable

    return Registry(
        cache=DbCache(),
        quota=DbQuota(),
        timetable=DbTimetable(),
        ledger=DbLedger(),
        faults=DbFaults(),
        hotels=DbHotels(),
    )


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
