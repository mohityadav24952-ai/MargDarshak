from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.db import get_engine

router = APIRouter(tags=["health"])
HEAD_REVISION = "0002"


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness; never touches the DB (safe for uptime pings)."""
    return {"status": "ok", "version": get_settings().app_version}


@router.get("/readyz")
async def readyz() -> JSONResponse:
    s = get_settings()
    body: dict[str, Any] = {
        "status": "ok",
        "db": "unconfigured",
        "migration": None,
        "providers": _provider_states(),
        "llm": _llm_states(),
    }
    engine = get_engine()
    if engine is None:
        body["status"] = "not_ready"
        return JSONResponse(body, status_code=503)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            rev = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one_or_none()
        body["db"] = "ok"
        body["migration"] = rev
        if rev != HEAD_REVISION:
            body["status"] = "migration_mismatch"
    except Exception as e:  # noqa: BLE001
        body["db"] = f"error: {type(e).__name__}"
        body["status"] = "not_ready"
    code = 200 if body["status"] == "ok" else 503
    body["env"] = s.app_env
    return JSONResponse(body, status_code=code)


def _provider_states() -> dict[str, str]:
    s = get_settings()
    return {
        "ignav": "configured" if s.ignav_api_key else "no_key",
        "serpapi": "configured" if s.serpapi_api_key else "no_key",
    }


def _llm_states() -> dict[str, str]:
    s = get_settings()
    keys = {
        "groq": s.groq_api_key,
        "cloudflare": s.cloudflare_api_token,
        "gemini": s.gemini_api_key,
        "openrouter": s.openrouter_api_key,
    }
    from app.agents.llm.router import router_health

    live = router_health()
    if live is not None:
        return live
    if s.llm_disabled:
        return dict.fromkeys(keys, "disabled")
    models = s.llm_models
    return {
        k: ("no_key" if not v else "configured" if models.get(k, {}).get("default") else "no_model")
        for k, v in keys.items()
    }
