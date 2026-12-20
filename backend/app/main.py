"""create_app(): routers, middleware, CORS, CSP/security headers, handlers, lifespan."""

from __future__ import annotations

import re
import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.config import get_settings
from app.db import dispose_engine, get_engine, init_engine, start_query_timer
from app.errors import install_handlers
from app.logging import configure_logging
from app.security.rate_limit import check_bucket, ip_key

log = structlog.get_logger()

API_PREFIX = "/api/v1"


def _routers() -> list[APIRouter]:
    from app.api.routes import health, locations, sessions

    routers = [health.router, sessions.router, locations.router]
    for name in (
        "planner",
        "searches",
        "options",
        "hotels",
        "journeys",
        "bookings",
        "approvals",
        "recovery",
        "notifications",
        "assist",
        "demo",
        "heritage",
    ):
        try:
            mod = __import__(f"app.api.routes.{name}", fromlist=["router"])
        except ModuleNotFoundError:
            continue  # added by later phases
        routers.append(mod.router)
    return routers


async def _startup() -> None:
    """Startup recovery hooks (§6.8 rule 3) are registered by later phases via app.startup_hooks."""
    from app import startup_hooks

    for hook in startup_hooks.HOOKS:
        try:
            await hook()
        except Exception:  # noqa: BLE001 — never block startup; next request retries lazily
            log.exception("startup_hook_failed", hook=getattr(hook, "__name__", str(hook)))


@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_engine() is None:
        init_engine()
    if get_engine() is not None:
        await _startup()
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(json_logs=s.is_production)
    app = FastAPI(
        title="MargDarshak API",
        version=s.app_version,
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    install_handlers(app)
    origin_re = re.compile(s.cors_origin_regex) if s.cors_origin_regex else None

    def _origin_allowed(origin: str) -> bool:
        return origin in s.cors_origin_list or bool(origin_re and origin_re.fullmatch(origin))

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request.state.request_id = rid
        structlog.contextvars.bind_contextvars(request_id=rid, route=request.url.path)
        start = time.perf_counter()
        queries = start_query_timer()
        try:
            if not request.url.path.endswith("/healthz"):
                check_bucket("ip:any", ip_key(request), s.rl_ip_per_minute)
            response = await call_next(request)
            if get_engine() is not None and not request.url.path.endswith(("/healthz", "/readyz")):
                from app.services import retention

                retention.maybe_run()
        except Exception as exc:
            from fastapi.responses import JSONResponse

            from app.errors import AppError, error_body

            if isinstance(exc, AppError):
                response = JSONResponse(
                    error_body(exc.code, exc.message, exc.details, rid),
                    status_code=exc.http_status,
                    headers=exc.headers,
                )
            else:
                raise
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        db_ms = round(queries.seconds * 1000, 1)
        # Where the time went (D-026): visible in the browser's Network > Timing tab and in the log line below.
        response.headers["Server-Timing"] = (
            f'app;dur={latency_ms}, db;dur={db_ms};desc="{queries.count} queries"'
        )
        origin = request.headers.get("origin")
        if origin and _origin_allowed(origin):
            response.headers["Timing-Allow-Origin"] = origin
        sid = getattr(request.state, "session_id", None)
        log.info(
            "request",
            method=request.method,
            status=response.status_code,
            latency_ms=latency_ms,
            db_ms=db_ms,
            db_queries=queries.count,
            session_id_hash=(str(sid)[:8] if sid else None),
        )
        structlog.contextvars.clear_contextvars()
        return response

    # Compress JSON over ~1 KB (results, journeys, OpenAPI). No endpoint streams, so buffering is safe (D-041).
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_origin_regex=s.cors_origin_regex,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],  # DELETE: remove a stay (D-035)
        allow_headers=["Content-Type", "X-Session-Token", "Idempotency-Key", "Authorization", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After", "Idempotent-Replayed"],
        allow_credentials=False,
    )
    for r in _routers():
        app.include_router(r, prefix=API_PREFIX)
    # Render health check path at root as well.
    from app.api.routes.health import healthz

    app.add_api_route("/healthz", healthz, include_in_schema=False)
    return app


app = create_app()
