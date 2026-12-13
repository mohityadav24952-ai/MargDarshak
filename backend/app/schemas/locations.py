from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

LocationKind = Literal["city", "rail_station", "airport", "bus_point"]


class LocationSuggestion(BaseModel):
    id: str
    kind: LocationKind
    name: str
    code: str | None = None
    state: str | None = None
    city_id: str | None = None
    city_name: str | None = None


class LocationSearchResponse(BaseModel):
    items: list[LocationSuggestion]


class LocationDetail(LocationSuggestion):
    lat: float | None = None
    lon: float | None = None
    has_airport: bool = False
    has_major_station: bool = False
    members: list[LocationSuggestion] = []
