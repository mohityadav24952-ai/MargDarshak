"""Sessions: create, read, switch mode (affects only new search sessions and journeys, §11.1)."""

from __future__ import annotations

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.config import get_settings
from app.db_models import AppSession
from app.errors import SessionInvalid
from app.repositories import ops as ops_repo
from app.schemas.sessions import SessionCreated, SessionOut, SessionPatch
from app.security.rate_limit import client_ip, ip_hash
from app.security.sessions import bearer_token, hash_token, new_token
from app.security.supabase_auth import verify_supabase_jwt


async def create_session(db: AsyncSession, request: Request) -> SessionCreated:
    demo = get_settings().demo_default
    jwt_token = bearer_token(request)
    if jwt_token:
        user_id = await verify_supabase_jwt(jwt_token)
        sess = await ops_repo.get_session_by_user(db, user_id)
        if sess is None:
            sess = await ops_repo.create_session(
                db, token_hash=None, user_id=user_id, demo_mode=demo, ip_hash=ip_hash(client_ip(request))
            )
        await db.commit()
        return SessionCreated(session_id=sess.id, token=None, demo_mode=sess.demo_mode, auth="supabase")
    token = new_token()
    sess = await ops_repo.create_session(
        db, token_hash=hash_token(token), user_id=None, demo_mode=demo, ip_hash=ip_hash(client_ip(request))
    )
    await db.commit()
    return SessionCreated(session_id=sess.id, token=token, demo_mode=sess.demo_mode, auth="token")


def to_out(sess: AppSession) -> SessionOut:
    return SessionOut(
        session_id=sess.id,
        demo_mode=sess.demo_mode,
        mode_changed_at=sess.mode_changed_at,
        preferences=sess.preferences or {},
        auth="supabase" if sess.user_id else "token",
    )


async def patch_session(db: AsyncSession, sess: AppSession, patch: SessionPatch) -> SessionOut:
    if sess is None:
        raise SessionInvalid()
    if patch.demo_mode is not None and patch.demo_mode != sess.demo_mode:
        # Only the session flag changes. Existing search sessions/journeys keep their own is_demo forever.
        sess.demo_mode = patch.demo_mode
        sess.mode_changed_at = clock.now()
    if patch.preferences is not None:
        sess.preferences = {**(sess.preferences or {}), **patch.preferences}
    await db.commit()
    return to_out(sess)
