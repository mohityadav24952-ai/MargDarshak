"""Haversine, road factor and intra-city/egress estimates (§4.2)."""

from __future__ import annotations

import math

ROAD_FACTOR = 1.4
CITY_SPEED_KMH = 22.0
TRANSFER_OVERHEAD_MIN = 20
ROAD_SPEED_KMH = 45.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def road_km(straight_km: float) -> float:
    return straight_km * ROAD_FACTOR


def intra_city_transfer_min(straight_km: float) -> int:
    """haversine_km × 1.4 / 22 km/h + 20 min (ESTIMATED)."""
    return int(round(road_km(straight_km) / CITY_SPEED_KMH * 60 + TRANSFER_OVERHEAD_MIN))


def road_duration_min(straight_km: float) -> int:
    """Flexible-timing road leg: road km / 45 km/h (§4.10)."""
    return int(round(road_km(straight_km) / ROAD_SPEED_KMH * 60))
