"""OSM hotels (§5.2): real property facts from the local hotels table (© OpenStreetMap contributors).

Property data STATIC; price and availability UNAVAILABLE; booking HANDOFF (the property's own website when
OSM has one, else a Google Maps search for the property — a documented public URL scheme).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import quote_plus

from app.domain.enums import Mode, Provenance
from app.providers.base import Capability, ProviderAdapter

ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"


@dataclass(frozen=True)
class Property:
    id: str
    city_id: str
    kind: str
    name: str
    lat: float
    lon: float
    address: str | None = None
    website: str | None = None
    stars: int | None = None
    tags: dict[str, Any] = field(default_factory=dict)


class HotelStore(Protocol):
    async def in_city(self, city_id: str, kinds: list[str] | None, limit: int) -> list[Property]: ...
    async def get(self, hotel_id: str) -> Property | None: ...


class MemoryHotels:
    def __init__(self, props: list[Property]):
        self.props = props

    async def in_city(self, city_id, kinds, limit):
        out = [p for p in self.props if p.city_id == city_id and (not kinds or p.kind in kinds)]
        return out[:limit]

    async def get(self, hotel_id):
        return next((p for p in self.props if p.id == hotel_id), None)


class DbHotels:
    async def in_city(self, city_id, kinds, limit):
        from sqlalchemy import select

        from app.db import session_scope
        from app.db_models import Hotel

        async with session_scope() as db:
            stmt = select(Hotel).where(Hotel.city_id == city_id)
            if kinds:
                stmt = stmt.where(Hotel.kind.in_(kinds))
            rows = (
                await db.execute(stmt.order_by(Hotel.stars.desc().nulls_last(), Hotel.name).limit(limit))
            ).scalars()
            return [_prop(r) for r in rows]

    async def get(self, hotel_id):
        from app.db import session_scope
        from app.db_models import Hotel

        async with session_scope() as db:
            r = await db.get(Hotel, hotel_id)
            return _prop(r) if r else None


def _prop(r) -> Property:
    return Property(
        r.id, r.city_id, r.kind, r.name, r.lat, r.lon, r.address, r.website, r.stars, r.tags or {}
    )


def handoff_url(p: Property, city_name: str = "") -> str:
    if p.website and p.website.startswith(("http://", "https://")):
        return p.website
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(f'{p.name} {city_name}'.strip())}"


def property_provenance() -> dict[str, dict]:
    return {
        "schedule": {"label": str(Provenance.STATIC), "source": "osm_hotels", "note": ATTRIBUTION},
        "price": {
            "label": str(Provenance.UNAVAILABLE),
            "source": "osm_hotels",
            "note": "prices are on the property's site",
        },
        "availability": {"label": str(Provenance.UNAVAILABLE), "source": "osm_hotels"},
        "booking": {"label": str(Provenance.HANDOFF), "source": "osm_hotels"},
    }


class OsmHotelsAdapter(ProviderAdapter):
    id = "osm_hotels"
    mode = Mode.HOTEL
    display_name = "OpenStreetMap hotels"
    capabilities = Capability.SEARCH | Capability.HANDOFF
    default_provenance = Provenance.STATIC
    attribution = ATTRIBUTION

    def __init__(self, store: HotelStore):
        self.store = store

    async def properties(
        self, city_id: str, kinds: list[str] | None = None, limit: int = 20
    ) -> list[Property]:
        return await self.store.in_city(city_id, kinds, limit)
