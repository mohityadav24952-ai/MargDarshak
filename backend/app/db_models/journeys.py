from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db_models.base import Base, ts_now


class Journey(Base):
    __tablename__ = "journeys"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_sessions.id", ondelete="CASCADE"))
    source_option_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("journey_options.id", ondelete="SET NULL")
    )
    parent_journey_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("journeys.id", ondelete="SET NULL")
    )
    is_demo: Mapped[bool] = mapped_column(Boolean)
    title: Mapped[str] = mapped_column(Text)
    origin_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"))
    destination_id: Mapped[str] = mapped_column(Text, ForeignKey("locations.id"))
    start_at: Mapped[datetime | None]
    end_at: Mapped[datetime | None]
    passengers: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_now()


class JourneyTraveller(Base):
    __tablename__ = "journey_travellers"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    idx: Mapped[int] = mapped_column(SmallInteger)
    full_name: Mapped[str] = mapped_column(Text)
    age: Mapped[int | None] = mapped_column(SmallInteger)
    traveller_type: Mapped[str] = mapped_column(Text)
