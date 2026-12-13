"""Core domain models (§4.1, §5.5, §9.4). Pydantic for lossless JSON snapshots; imports nothing from the app."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.enums import BookingMode, ComfortProfile, Mode, Provenance, RiskLevel, Strictness
from app.domain.money import PriceRange

T = TypeVar("T")


class ProvenanceTag(BaseModel):
    model_config = ConfigDict(frozen=True)
    label: Provenance
    source: str | None = None
    fetched_at: datetime | None = None
    expires_at: datetime | None = None
    note: str | None = None


class ProvenanceSet(BaseModel):
    """One tag per facet; copied unchanged through every hop (§5.5)."""

    model_config = ConfigDict(frozen=True)
    schedule: ProvenanceTag
    price: ProvenanceTag
    availability: ProvenanceTag
    booking: ProvenanceTag

    @classmethod
    def uniform(cls, label: Provenance, source: str, **kw) -> ProvenanceSet:
        t = ProvenanceTag(label=label, source=source, **kw)
        return cls(schedule=t, price=t, availability=t, booking=t)

    def facets(self) -> list[ProvenanceTag]:
        return [self.schedule, self.price, self.availability, self.booking]


class Attr(BaseModel, Generic[T]):
    """Every attribute carries its own provenance; value None = not known (never a guessed default)."""

    model_config = ConfigDict(frozen=True)
    value: T | None = None
    provenance: Provenance = Provenance.UNAVAILABLE

    @classmethod
    def unknown(cls) -> Attr[T]:
        return cls(value=None, provenance=Provenance.UNAVAILABLE)


class StopPoint(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str
    time: str | None = None  # HH:MM local
    location_id: str | None = None


class Seat(BaseModel):
    model_config = ConfigDict(frozen=True)
    seat_no: str
    seat_type: Literal["sleeper", "seater", "semi_sleeper"]
    deck: Literal["lower", "upper"] = "lower"
    berth: Literal["single", "double"] | None = None
    price_minor: int
    available: bool


class SeatMap(BaseModel):
    model_config = ConfigDict(frozen=True)
    seats: list[Seat] = []


class FeeRule(BaseModel):
    model_config = ConfigDict(frozen=True)
    hours_before_departure: int  # rule applies when cancelling at least this many hours before
    fee_pct: float  # fraction of fare kept as fee
    flat_fee_minor: int = 0


class BusAttributes(BaseModel):
    model_config = ConfigDict(frozen=True)
    operator_id: Attr[str] = Attr[str].unknown()
    operator_name: Attr[str] = Attr[str].unknown()
    ac: Attr[bool] = Attr[bool].unknown()
    seat_types: Attr[list[Literal["sleeper", "seater", "semi_sleeper"]]] = Attr[
        list[Literal["sleeper", "seater", "semi_sleeper"]]
    ].unknown()
    berth_types: Attr[list[Literal["single", "double"]]] = Attr[list[Literal["single", "double"]]].unknown()
    layout: Attr[Literal["1+1", "2+1", "2+2", "1+1+1"]] = Attr[
        Literal["1+1", "2+1", "2+2", "1+1+1"]
    ].unknown()
    coach_make: Attr[
        Literal["volvo", "scania", "mercedes_benz", "bharatbenz", "ashok_leyland", "eicher", "tata", "other"]
    ] = Attr[
        Literal["volvo", "scania", "mercedes_benz", "bharatbenz", "ashok_leyland", "eicher", "tata", "other"]
    ].unknown()
    multi_axle: Attr[bool] = Attr[bool].unknown()
    class_tier: Attr[Literal["luxury", "premium", "standard"]] = Attr[
        Literal["luxury", "premium", "standard"]
    ].unknown()
    amenities: Attr[list[str]] = Attr[list[str]].unknown()
    boarding_points: Attr[list[StopPoint]] = Attr[list[StopPoint]].unknown()
    dropping_points: Attr[list[StopPoint]] = Attr[list[StopPoint]].unknown()
    seats_available: Attr[int] = Attr[int].unknown()
    seat_map: Attr[SeatMap] = Attr[SeatMap].unknown()
    cancellation_rules: Attr[list[FeeRule]] = Attr[list[FeeRule]].unknown()


class TrainAttributes(BaseModel):
    model_config = ConfigDict(frozen=True)
    train_number: str
    train_type: str | None = None
    classes_available: list[str] = []
    running_days_verified: bool = False
    timetable_year: int | None = None


class FlightAttributes(BaseModel):
    model_config = ConfigDict(frozen=True)
    airline: str
    flight_numbers: list[str] = []
    stops: int = 0
    cabin_bag_kg: Attr[int] = Attr[int].unknown()
    checked_bag_kg: Attr[int] = Attr[int].unknown()
    fare_family: Attr[str] = Attr[str].unknown()
    refundable: Attr[bool] = Attr[bool].unknown()


class FareClass(BaseModel):
    model_config = ConfigDict(frozen=True)
    code: str  # SL, 3A, 2A, ... or fare family
    price: PriceRange | None = None
    provenance: Provenance = Provenance.UNAVAILABLE


class LocationRef(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    kind: str
    name: str
    city_id: str | None = None
    code: str | None = None
    lat: float | None = None
    lon: float | None = None
    has_airport: bool = False
    has_major_station: bool = False

    @property
    def city(self) -> str:
        return self.id if self.kind == "city" else (self.city_id or self.id)


class LegQuery(BaseModel):
    model_config = ConfigDict(frozen=True)
    mode: Mode
    origin: LocationRef
    destination: LocationRef
    date: date
    earliest_departure: datetime | None = None
    passengers: int = 1
    is_demo: bool = False
    origin_points: tuple[str, ...] = ()  # concrete station/airport/bus-point ids of the origin city
    destination_points: tuple[str, ...] = ()
    origin_codes: tuple[str, ...] = ()  # IATA / station codes aligned with *_points
    destination_codes: tuple[str, ...] = ()


class LegOption(BaseModel):
    model_config = ConfigDict(frozen=True)
    option_ref: str
    mode: Mode
    offer_provider_id: str
    service_name: str
    from_loc: str
    to_loc: str
    from_city: str
    to_city: str
    depart_at: datetime | None  # None = flexible timing (road estimate)
    arrive_at: datetime | None
    duration_min: int
    price: PriceRange | None  # per passenger; None = UNAVAILABLE
    classes: list[FareClass] = []
    attributes: FlightAttributes | TrainAttributes | BusAttributes | None = None
    provenance: ProvenanceSet
    booking_mode: BookingMode
    handoff_url: str | None = None
    is_simulated: bool = False
    overnight: bool = False
    checked_bags: bool = False
    distance_km: float | None = None
    service_id: str = ""  # provider service id (flight no., train no., sim departure id)
    offer_id: str | None = None  # supplier offer id needed for on-demand handoff links (e.g. ignav_id)

    @property
    def is_flexible(self) -> bool:
        return self.depart_at is None

    @staticmethod
    def make_ref(provider: str, service_id: str, depart: datetime | None, extra: str = "") -> str:
        raw = f"{provider}|{service_id}|{depart.isoformat() if depart else 'flex'}|{extra}"
        return hashlib.sha256(raw.encode()).hexdigest()[:24]


@dataclass
class TransferInfo:
    hub: str
    transfer_min: int  # intra-city transfer time between arrival and departure points
    required_buffer_min: int
    gap_min: int
    margin_min: int
    risk: RiskLevel
    transfer_provenance: Provenance = Provenance.ESTIMATED
    overnight_layover: bool = False


@dataclass
class Metrics:
    cost: PriceRange
    cost_mid: int
    duration_min: int
    waiting_min: int
    transfers: int
    comfort: float
    risk: float  # 0 SAFE .. 1 RISKY
    risk_level: RiskLevel
    confidence: float
    arrive_city_centre_at: datetime | None = None
    egress_min: int = 0


@dataclass
class Itinerary:
    legs: tuple[LegOption, ...]
    transfers: tuple[TransferInfo, ...] = ()
    metrics: Metrics | None = None
    template: str = "T0"
    flags: set[str] = field(default_factory=set)  # OVER_BUDGET, LATE, OVERNIGHT_LAYOVER ...
    reasons: list[dict[str, Any]] = field(default_factory=list)
    score: float = 0.0
    label: str | None = None
    variants: list[Itinerary] = field(default_factory=list)

    @property
    def depart_at(self) -> datetime | None:
        return self.legs[0].depart_at if self.legs else None

    @property
    def arrive_at(self) -> datetime | None:
        return self.legs[-1].arrive_at if self.legs else None

    @property
    def contains_simulated(self) -> bool:
        return any(leg.is_simulated for leg in self.legs)

    @property
    def signature(self) -> str:
        return ">".join(f"{leg.mode}:{leg.from_loc}:{leg.to_loc}:{leg.service_id}" for leg in self.legs)

    @property
    def shape(self) -> str:
        """Modes + hubs, used for 60-minute variant collapsing and diversity."""
        return ">".join(f"{leg.mode}:{leg.from_city}:{leg.to_city}" for leg in self.legs)


# ---- Requirements (§9.4) ---------------------------------------------------------------------------


class DepartWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    from_: time = Field(time(0, 0), alias="from")
    to: time = time(23, 59)


class Passengers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    adults: int = Field(1, ge=0, le=9)
    children: int = Field(0, ge=0, le=9)

    @property
    def total(self) -> int:
        return self.adults + self.children

    @model_validator(mode="after")
    def _range(self) -> Passengers:
        if not 1 <= self.total <= 9:
            raise ValueError("passengers must total 1–9")
        return self


class HotelNeed(BaseModel):
    model_config = ConfigDict(extra="forbid")
    needed: bool = False
    nights: int = Field(1, ge=1, le=30)
    kind: list[Literal["hotel", "hostel", "guest_house", "motel"]] = ["hotel"]


class StrictnessSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    budget: Strictness = Strictness.HARD
    arrive_by: Strictness = Strictness.HARD
    modes: Strictness = Strictness.PREFERENCE


class TripRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    origin_id: str | None = Field(None, max_length=80)
    destination_id: str | None = Field(None, max_length=80)
    depart_date: date | None = None
    depart_window: DepartWindow = DepartWindow()
    passengers: Passengers | None = None
    budget_max_minor: int | None = Field(None, gt=0)
    arrive_by: datetime | None = None
    arrive_by_point: Literal["city_centre", "station_or_airport"] = "city_centre"
    max_duration_min: int | None = Field(None, gt=0, le=4320)
    comfort: ComfortProfile = ComfortProfile.BALANCED
    modes: list[Literal["FLIGHT", "TRAIN", "BUS"]] = ["FLIGHT", "TRAIN", "BUS"]
    allow_overnight_layover: bool = False
    hotel: HotelNeed = HotelNeed()
    return_date: date | None = None
    notes: str = Field("", max_length=500)
    strictness: StrictnessSet = StrictnessSet()

    @field_validator("modes")
    @classmethod
    def _modes_nonempty(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("at least one mode")
        return list(dict.fromkeys(v))


class RequirementsPatch(BaseModel):
    """Partial update; unset fields leave earlier answers untouched (§3.2)."""

    model_config = ConfigDict(extra="ignore")
    origin_id: str | None = None
    destination_id: str | None = None
    origin_text: str | None = Field(None, max_length=80)
    destination_text: str | None = Field(None, max_length=80)
    depart_date: date | None = None
    depart_window: DepartWindow | None = None
    passengers: Passengers | None = None
    budget_max_minor: int | None = Field(None, gt=0)
    arrive_by: datetime | None = None
    arrive_by_point: Literal["city_centre", "station_or_airport"] | None = None
    max_duration_min: int | None = Field(None, gt=0, le=4320)
    comfort: ComfortProfile | None = None
    modes: list[Literal["FLIGHT", "TRAIN", "BUS"]] | None = None
    allow_overnight_layover: bool | None = None
    hotel: HotelNeed | None = None
    return_date: date | None = None
    strictness: StrictnessSet | None = None
