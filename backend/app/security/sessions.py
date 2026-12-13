"""Session tokens (256-bit, SHA-256 + pepper) and require_session (X-Session-Token or Supabase JWT, D-001)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.config import get_settings
from app.db import get_db
from app.db_models import AppSession
from app.errors import SessionInvalid
from app.repositories import ops as ops_repo
from app.security.supabase_auth import verify_supabase_jwt


def new_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits


def hash_token(token: str) -> bytes:
    pepper = get_settings().session_token_pepper.encode()
    return hashlib.sha256(pepper + token.encode()).digest()


def bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return None


async def resolve_session(request: Request, db: AsyncSession, *, create_for_jwt: bool = True) -> AppSession:
    token = request.headers.get("x-session-token")
    sess: AppSession | None = None
    if token:
        sess = await ops_repo.get_session_by_token_hash(db, hash_token(token))
    elif (jwt_token := bearer_token(request)) is not None:
        user_id = await verify_supabase_jwt(jwt_token)
        sess = await ops_repo.get_session_by_user(db, user_id)
        if sess is None and create_for_jwt:
            sess = await ops_repo.create_session(
                db, token_hash=None, user_id=user_id, demo_mode=get_settings().demo_default
            )
            await db.commit()
    if sess is None:
        raise SessionInvalid()
    if clock.now() - sess.last_seen_at > timedelta(minutes=1):
        await ops_repo.touch_session(db, sess.id)
        await db.commit()
    request.state.session_id = sess.id
    return sess


async def require_session(request: Request, db: AsyncSession = Depends(get_db)) -> AppSession:
    return await resolve_session(request, db)
