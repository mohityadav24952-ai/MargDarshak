"""Paise arithmetic and price ranges. Money is integer paise (amount_minor, INR)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, model_validator


def rupees(r: float) -> int:
    return int(round(r * 100))


def whole_rupees(minor: int) -> int:
    """Paise → whole rupees for display, half up: the same value the UI shows (Math.round(minor / 100))."""
    return (minor + 50) // 100


class PriceRange(BaseModel):
    """Per-passenger price range in paise. An exact price has min == max."""

    model_config = ConfigDict(frozen=True)
    min_minor: int
    max_minor: int
    currency: str = "INR"

    @model_validator(mode="after")
    def _ordered(self) -> PriceRange:
        if self.min_minor < 0 or self.max_minor < self.min_minor:
            raise ValueError("invalid price range")
        return self

    @classmethod
    def exact(cls, minor: int) -> PriceRange:
        return cls(min_minor=minor, max_minor=minor)

    @classmethod
    def around(cls, minor: int, pct: float) -> PriceRange:
        return cls(min_minor=int(round(minor * (1 - pct))), max_minor=int(round(minor * (1 + pct))))

    @property
    def mid(self) -> int:
        return (self.min_minor + self.max_minor) // 2

    @property
    def is_exact(self) -> bool:
        return self.min_minor == self.max_minor

    def total(self, pax: int) -> PriceRange:
        return PriceRange(min_minor=self.min_minor * pax, max_minor=self.max_minor * pax)

    def __add__(self, other: PriceRange) -> PriceRange:
        return PriceRange(
            min_minor=self.min_minor + other.min_minor, max_minor=self.max_minor + other.max_minor
        )


ZERO = PriceRange(min_minor=0, max_minor=0)


def sum_ranges(ranges: list[PriceRange]) -> PriceRange:
    out = ZERO
    for r in ranges:
        out = out + r
    return out


def pct_change(old_minor: int, new_minor: int) -> float:
    return 0.0 if old_minor == 0 else (new_minor - old_minor) / old_minor
