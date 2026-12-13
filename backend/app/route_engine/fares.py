"""Fare estimates (§4.10, §4.11). Every value here is ESTIMATED and shown as a range, never a single number.

Train: distance-slab estimate per class (product approximation of published per-km levels, ±15%).
Road: ₹1.2–2.4 per road km. Cab: ₹14–22 per km + ₹60 base.
"""

from __future__ import annotations

from app.domain.money import PriceRange, rupees

TRAIN_RANGE_PCT = 0.15
# class: (per_km_rupees, minimum_rupees, reservation+superfast-ish fixed add-on in rupees)
TRAIN_CLASS_RATES: dict[str, tuple[float, int, int]] = {
    "2S": (0.25, 60, 15),
    "SL": (0.45, 150, 40),
    "CC": (1.05, 250, 60),
    "3E": (1.00, 300, 60),
    "3A": (1.15, 350, 60),
    "2A": (1.65, 500, 75),
    "EC": (2.10, 600, 75),
    "FC": (1.60, 450, 60),
    "1A": (2.70, 800, 100),
}
CLASS_ORDER = ["2S", "SL", "CC", "3E", "3A", "FC", "2A", "EC", "1A"]


def train_class_fare(cls: str, km: float) -> PriceRange | None:
    rate = TRAIN_CLASS_RATES.get(cls)
    if rate is None or km <= 0:
        return None
    per_km, minimum, fixed = rate
    point = max(minimum, per_km * km) + fixed
    return PriceRange.around(rupees(point), TRAIN_RANGE_PCT)


def cheapest_train_fare(classes: list[str], km: float) -> PriceRange | None:
    for c in CLASS_ORDER:
        if c in classes:
            return train_class_fare(c, km)
    return train_class_fare("SL", km)


def road_fare(road_km: float) -> PriceRange:
    return PriceRange(min_minor=rupees(1.2 * road_km), max_minor=rupees(2.4 * road_km))


def cab_fare(road_km: float) -> PriceRange:
    return PriceRange(min_minor=rupees(60 + 14 * road_km), max_minor=rupees(60 + 22 * road_km))
