from __future__ import annotations

from datetime import datetime, time
from typing import Any

from sqlalchemy import ARRAY, Boolean, Float, ForeignKey, Integer, Numeric, SmallInteger, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db_models.base import Base


class Location(Base):
    __tablename__ = "locations"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    alt_names: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    code: Mapped[str | None] = mapped_column(Text)
    city_id: Mapped[str | None] = mapped_column(Text, ForeignKey("locations.id"))
    state: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str] = mapped_column(Text, default="IN")
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    popularity: Mapped[int] = mapped_column(Integer, default=0)
    hub_rank: Mapped[int | None] = mapped_column(Integer)
    has_airport: Mapped[bool] = mapped_column(Boolean, default=False)
    has_major_station: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(Text)
    search_text: Mapped[str] = mapped_column(Text)


class TransferTime(Base):
    __tablename__ = "transfer_times"
    from_location_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"), primary_key=True)
    to_location_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"), primary_key=True)
    minutes: Mapped[int] = mapped_column(Integer)
    distance_km: Mapped[float | None] = mapped_column(Numeric(7, 1))
    provenance: Mapped[str] = mapped_column(Text)


class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    mode: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    capabilities: Mapped[list[str]] = mapped_column(ARRAY(Text))
    is_simulated: Mapped[bool] = mapped_column(Boolean)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    attribution: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None]


class Train(Base):
    __tablename__ = "trains"
    number: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    train_type: Mapped[str | None] = mapped_column(Text)
    classes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    running_days: Mapped[int | None] = mapped_column(SmallInteger)
    dataset_version: Mapped[str] = mapped_column(Text)
    timetable_year: Mapped[int | None] = mapped_column(SmallInteger)


class TrainStop(Base):
    __tablename__ = "train_stops"
    train_number: Mapped[str] = mapped_column(
        Text, ForeignKey("trains.number", ondelete="CASCADE"), primary_key=True
    )
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"))
    arrival_time: Mapped[time | None] = mapped_column(Time)
    departure_time: Mapped[time | None] = mapped_column(Time)
    day_offset: Mapped[int] = mapped_column(SmallInteger, default=0)
    distance_km: Mapped[int | None] = mapped_column(Integer)


class Hotel(Base):
    __tablename__ = "hotels"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    city_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"))
    kind: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    address: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    stars: Mapped[int | None] = mapped_column(SmallInteger)
    tags: Mapped[dict[str, Any]] = mapped_column(default=dict)
    osm_version: Mapped[int | None] = mapped_column(Integer)
    fetched_at: Mapped[datetime]


class HeritageSite(Base):
    """D-015: ASI monument + Commons photo attribution (DDL: migrations/sql/0002_heritage_sites.sql)."""

    __tablename__ = "heritage_sites"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    asi_name: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    district: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    asi_circle: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    city_id: Mapped[str | None] = mapped_column(Text, ForeignKey("locations.id"))
    city_distance_km: Mapped[float | None] = mapped_column(Numeric(6, 1))
    category: Mapped[str] = mapped_column(Text)
    wikidata_id: Mapped[str | None] = mapped_column(Text, unique=True)
    asi_monument_id: Mapped[str | None] = mapped_column(Text)
    commons_category: Mapped[str | None] = mapped_column(Text)
    is_unesco: Mapped[bool] = mapped_column(Boolean, default=False)
    sitelinks: Mapped[int] = mapped_column(Integer, default=0)
    prominence_rank: Mapped[int] = mapped_column(Integer)
    images: Mapped[list[Any]] = mapped_column(default=list)
    provenance: Mapped[str] = mapped_column(Text, default="STATIC")
    source: Mapped[str] = mapped_column(Text)
    search_text: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime | None]
