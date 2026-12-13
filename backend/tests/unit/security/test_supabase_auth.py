"""D-001: Supabase JWT verification (HS256 secret and ES256 via JWKS)."""

from __future__ import annotations

import json
import time
import uuid

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives.asymmetric import ec

from app.config import Settings
from app.errors import SessionInvalid
from app.security.supabase_auth import reset_jwks_cache, verify_supabase_jwt

URL = "https://proj.supabase.co"


def _claims(**over):
    c = {
        "sub": str(uuid.uuid4()),
        "aud": "authenticated",
        "iss": f"{URL}/auth/v1",
        "exp": int(time.time()) + 600,
        "role": "authenticated",
        "is_anonymous": True,
    }
    c.update(over)
    return c


async def test_hs256_valid_and_wrong_audience():
    s = Settings(supabase_url=URL, supabase_jwt_secret="x" * 40)
    claims = _claims()
    tok = jwt.encode(claims, "x" * 40, algorithm="HS256")
    assert str(await verify_supabase_jwt(tok, s)) == claims["sub"]
    bad = jwt.encode(_claims(aud="anon"), "x" * 40, algorithm="HS256")
    with pytest.raises(SessionInvalid):
        await verify_supabase_jwt(bad, s)


async def test_expired_rejected():
    s = Settings(supabase_url=URL, supabase_jwt_secret="x" * 40)
    tok = jwt.encode(_claims(exp=int(time.time()) - 10), "x" * 40, algorithm="HS256")
    with pytest.raises(SessionInvalid):
        await verify_supabase_jwt(tok, s)


@respx.mock
async def test_es256_via_jwks():
    reset_jwks_cache()
    key = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key()))
    jwk.update({"kid": "k1", "alg": "ES256", "use": "sig"})
    respx.get(f"{URL}/auth/v1/.well-known/jwks.json").mock(
        return_value=httpx.Response(200, json={"keys": [jwk]})
    )
    s = Settings(supabase_url=URL)
    claims = _claims()
    tok = jwt.encode(claims, key, algorithm="ES256", headers={"kid": "k1"})
    assert str(await verify_supabase_jwt(tok, s)) == claims["sub"]
    other = ec.generate_private_key(ec.SECP256R1())
    forged = jwt.encode(claims, other, algorithm="ES256", headers={"kid": "k1"})
    with pytest.raises(SessionInvalid):
        await verify_supabase_jwt(forged, s)


async def test_hs256_refused_without_secret():
    s = Settings(supabase_url=URL)
    tok = jwt.encode(_claims(), "y" * 40, algorithm="HS256")
    with pytest.raises(SessionInvalid):
        await verify_supabase_jwt(tok, s)
