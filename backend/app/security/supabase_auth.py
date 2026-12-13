"""Supabase Auth JWT verification (DECISIONS D-001).

Asymmetric keys via JWKS ({SUPABASE_URL}/auth/v1/.well-known/jwks.json) are preferred; HS256 with
SUPABASE_JWT_SECRET is the legacy fallback. Checks aud, exp and iss. Returns the auth user id (sub).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import httpx
import jwt

from app.config import Settings, get_settings
from app.errors import SessionInvalid

_JWKS_TTL = 3600


@dataclass
class _JwksCache:
    keys: dict[str, jwt.PyJWK]
    fetched: float


_jwks: _JwksCache | None = None


async def _get_jwks(settings: Settings, client: httpx.AsyncClient | None = None) -> dict[str, jwt.PyJWK]:
    global _jwks
    if _jwks and time.monotonic() - _jwks.fetched < _JWKS_TTL:
        return _jwks.keys
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    own = client is None
    client = client or httpx.AsyncClient(timeout=5)
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
    finally:
        if own:
            await client.aclose()
    keys = {}
    for k in data.get("keys", []):
        try:
            keys[k.get("kid", "")] = jwt.PyJWK(k)
        except jwt.PyJWKError:
            continue
    _jwks = _JwksCache(keys, time.monotonic())
    return keys


def reset_jwks_cache() -> None:
    global _jwks
    _jwks = None


def supabase_auth_enabled(settings: Settings | None = None) -> bool:
    s = settings or get_settings()
    return bool(s.supabase_url or s.supabase_jwt_secret)


async def verify_supabase_jwt(
    token: str, settings: Settings | None = None, client: httpx.AsyncClient | None = None
) -> uuid.UUID:
    s = settings or get_settings()
    if not supabase_auth_enabled(s):
        raise SessionInvalid("Supabase Auth is not configured.")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as e:
        raise SessionInvalid("Malformed auth token.") from e
    alg = header.get("alg", "")
    issuer = f"{s.supabase_url.rstrip('/')}/auth/v1" if s.supabase_url else None
    opts = {"require": ["exp", "sub"]}
    try:
        if alg == "HS256":
            if not s.supabase_jwt_secret:
                raise SessionInvalid("HS256 tokens are not accepted.")
            claims = jwt.decode(
                token,
                s.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=s.supabase_jwt_audience,
                issuer=issuer,
                options=opts,
            )
        elif alg in ("ES256", "RS256"):
            if not s.supabase_url:
                raise SessionInvalid("JWKS not configured.")
            keys = await _get_jwks(s, client)
            key = keys.get(header.get("kid", ""))
            if key is None:
                reset_jwks_cache()
                key = (await _get_jwks(s, client)).get(header.get("kid", ""))
            if key is None:
                raise SessionInvalid("Unknown signing key.")
            claims = jwt.decode(
                token, key, algorithms=[alg], audience=s.supabase_jwt_audience, issuer=issuer, options=opts
            )
        else:
            raise SessionInvalid("Unsupported token algorithm.")
    except jwt.PyJWTError as e:
        raise SessionInvalid("Invalid or expired auth token.") from e
    try:
        return uuid.UUID(claims["sub"])
    except (ValueError, KeyError) as e:
        raise SessionInvalid("Token subject is not a user id.") from e
