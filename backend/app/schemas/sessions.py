from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import StrictModel


class SessionCreated(BaseModel):
    session_id: uuid.UUID
    token: str | None = Field(
        None, description="Present for token sessions; absent for Supabase-JWT sessions."
    )
    demo_mode: bool
    auth: str = Field(description="'token' or 'supabase'")


class SessionOut(BaseModel):
    session_id: uuid.UUID
    demo_mode: bool
    mode_changed_at: datetime | None = None
    preferences: dict[str, Any] = {}
    auth: str


class SessionPatch(StrictModel):
    demo_mode: bool | None = None
    preferences: dict[str, Any] | None = Field(None, max_length=20)
