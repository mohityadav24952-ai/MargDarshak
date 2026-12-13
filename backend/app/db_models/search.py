from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, LargeBinary, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db_models.base import Base, ts_now


class AppSession(Base):
    __tablename__ = "app_sessions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    token_hash: Mapped[bytes | None] = mapped_column(LargeBinary, unique=True)
    user_id: Mapped[uuid.UUID | None]
    demo_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    mode_changed_at: Mapped[datetime | None]
    preferences: Mapped[dict[str, Any]] = mapped_column(default=dict)
    ip_hash: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = ts_now()
    last_seen_at: Mapped[datetime] = ts_now()


class SearchSession(Base):
    __tablename__ = "search_sessions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_sessions.id", ondelete="CASCADE"))
    is_demo: Mapped[bool] = mapped_column(Boolean)
    trip_direction: Mapped[str] = mapped_column(Text, default="outbound")
    outbound_journey_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("journeys.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(Text)
    requirements: Mapped[dict[str, Any]] = mapped_column(default=dict)
    requirements_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = ts_now()
    updated_at: Mapped[datetime] = ts_now()


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    search_session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("search_sessions.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = ts_now()


class SearchRun(Base):
    __tablename__ = "search_runs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    search_session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("search_sessions.id", ondelete="CASCADE"))
    requirements_version: Mapped[int] = mapped_column(Integer)
    requirements_snapshot: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(Text)
    progress: Mapped[list[Any]] = mapped_column(default=list)
    stats: Mapped[dict[str, Any]] = mapped_column(default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    heartbeat_at: Mapped[datetime | None]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class JourneyOption(Base):
    __tablename__ = "journey_options"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    search_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("search_runs.id", ondelete="CASCADE"))
    rank: Mapped[int] = mapped_column(Integer)
    label: Mapped[str | None] = mapped_column(Text)
    signature: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Numeric(8, 4))
    cost_min_minor: Mapped[int] = mapped_column(BigInteger)
    cost_max_minor: Mapped[int] = mapped_column(BigInteger)
    duration_min: Mapped[int] = mapped_column(Integer)
    transfers: Mapped[int] = mapped_column(Integer)
    depart_at: Mapped[datetime | None]
    arrive_at: Mapped[datetime | None]
    risk_level: Mapped[str] = mapped_column(Text)
    provenance_summary: Mapped[str] = mapped_column(Text)
    contains_simulated: Mapped[bool] = mapped_column(Boolean)
    legs: Mapped[list[Any]]
    reasons: Mapped[list[Any]]
    derived_from_option_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("journey_options.id"))
    created_at: Mapped[datetime] = ts_now()
