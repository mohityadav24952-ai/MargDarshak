"""Flexible-timing road leg (§4.10): duration = road km / 45 km/h, fare ₹1.2–2.4 per road km, ESTIMATED.

Never presented as a bus service: no operator, no departure time, every bus attribute UNAVAILABLE.
"""

from __future__ import annotations

from app.domain.enums import BookingMode, Mode, Provenance
from app.domain.models import BusAttributes, LegOption, LegQuery, ProvenanceSet, ProvenanceTag
from app.providers.base import Capability, ProviderAdapter, SearchResult
from app.providers.buses.handoff import bus_route_url
from app.route_engine import fares
from app.route_engine.geo import haversine_km, road_duration_min, road_km

SOURCE = "road_estimate"


def _point(points: tuple[str, ...], fallback: str) -> str:
    return next((p for p in points if p.startswith("busp:")), fallback)


class RoadEstimateAdapter(ProviderAdapter):
    id = "road_estimate"
    mode = Mode.BUS
    display_name = "Road journey estimate"
    capabilities = Capability.SEARCH
    default_provenance = Provenance.ESTIMATED

    async def search(self, q: LegQuery) -> SearchResult:
        o, d = q.origin, q.destination
        if None in (o.lat, o.lon, d.lat, d.lon):
            return SearchResult(
                provenance=Provenance.UNAVAILABLE, note="coordinates unknown; no road estimate"
            )
        straight = haversine_km(o.lat, o.lon, d.lat, d.lon)
        km = road_km(straight)
        est = ProvenanceTag(
            label=Provenance.ESTIMATED, source=SOURCE, note="road km / 45 km/h; ₹1.2–2.4 per km"
        )
        opt = LegOption(
            option_ref=LegOption.make_ref(self.id, f"{o.id}>{d.id}", None, q.date.isoformat()),
            mode=Mode.BUS,
            offer_provider_id=self.id,
            service_name=f"Road journey {o.name} → {d.name} (estimate, timing flexible)",
            from_loc=_point(q.origin_points, o.id),
            to_loc=_point(q.destination_points, d.id),
            from_city=o.city,
            to_city=d.city,
            depart_at=None,
            arrive_at=None,
            duration_min=road_duration_min(straight),
            price=fares.road_fare(km),
            attributes=BusAttributes(),
            provenance=ProvenanceSet(
                schedule=est,
                price=est,
                availability=ProvenanceTag(label=Provenance.UNAVAILABLE, source=SOURCE),
                booking=ProvenanceTag(label=Provenance.HANDOFF, source="bus_handoff"),
            ),
            booking_mode=BookingMode.HANDOFF,
            handoff_url=bus_route_url(o.city, d.city),
            distance_km=round(km, 1),
            service_id=f"road:{o.id}>{d.id}",
        )
        return SearchResult(real_options=[opt], provenance=Provenance.ESTIMATED)
