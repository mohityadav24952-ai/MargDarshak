from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db_models.base import Base, ts_now


class ApiIdempotency(Base):
    __tablename__ = "api_idempotency"
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    endpoint: Mapped[str] = mapped_column(Text)
    request_hash: Mapped[str] = mapped_column(Text)
    status_code: Mapped[int | None] = mapped_column(Integer)
    response_body: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = ts_now()


class SimLedger(Base):
    __tablename__ = "sim_ledger"
    idempotency_key: Mapped[str] = mapped_column(Text, primary_key=True)
    provider_id: Mapped[str] = mapped_column(Text, ForeignKey("providers.id"))
    operation: Mapped[str] = mapped_column(Text)
    client_reference: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    supplier_ref: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = ts_now()


class ProviderCache(Base):
    __tablename__ = "provider_cache"
    cache_key: Mapped[str] = mapped_column(Text, primary_key=True)
    provider_id: Mapped[str] = mapped_column(Text)
    query: Mapped[dict[str, Any]]
    response: Mapped[dict[str, Any]]
    fetched_at: Mapped[datetime]
    expires_at: Mapped[datetime]


class UsageCounter(Base):
    __tablename__ = "usage_counters"
    scope: Mapped[str] = mapped_column(Text, primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    window_start: Mapped[datetime] = mapped_column(primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_sessions.id", ondelete="CASCADE"))
    journey_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean)
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = ts_now()


class DemoScenario(Base):
    __tablename__ = "demo_scenarios"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    setup: Mapped[dict[str, Any]]
    faults: Mapped[list[Any]]
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class DemoFault(Base):
    __tablename__ = "demo_faults"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    journey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"))
    target: Mapped[dict[str, Any]]
    fault_type: Mapped[str] = mapped_column(Text)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    remaining_uses: Mapped[int] = mapped_column(Integer, default=1)
    due_at: Mapped[datetime | None]
    fired_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = ts_now()
