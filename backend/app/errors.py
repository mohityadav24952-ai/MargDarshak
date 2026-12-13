"""AppError hierarchy, error codes (§9.4) and exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    code = "INTERNAL"
    http_status = 500
    message = "Something went wrong."

    def __init__(
        self,
        message: str | None = None,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ):
        self.message = message or self.message
        self.details = details or {}
        self.headers = headers or {}
        super().__init__(self.message)


class ValidationFailed(AppError):
    code, http_status, message = "VALIDATION_ERROR", 400, "Some fields are invalid."


class SessionInvalid(AppError):
    code, http_status, message = "SESSION_INVALID", 401, "Session missing or unknown."


class DemoOnly(AppError):
    code, http_status, message = "DEMO_ONLY", 403, "This action is available only in Demo Mode."


class DemoIsolationError(AppError):
    code, http_status, message = "DEMO_ISOLATION", 403, "Simulated actions are not allowed on live data."


class NotFound(AppError):
    code, http_status, message = "NOT_FOUND", 404, "Not found."


class Conflict(AppError):
    code, http_status, message = "CONFLICT", 409, "Conflict."


class SagaActive(Conflict):
    code, message = "SAGA_ACTIVE", "Another booking operation is already running for this journey."


class LegNotBookable(Conflict):
    code, message = "LEG_NOT_BOOKABLE", "This leg cannot be booked in its current state."


class IllegalTransition(Conflict):
    code, message = "ILLEGAL_TRANSITION", "That state change is not allowed."


class ApprovalInvalid(Conflict):
    code, message = "APPROVAL_INVALID", "Approval is invalid, expired or does not match."


class OptionStale(Conflict):
    code, message = "OPTION_STALE", "This recovery option is no longer valid; options were regenerated."


class ApprovalRequired(Conflict):
    code, message = "APPROVAL_REQUIRED", "This action needs your approval first."


class QuoteStale(AppError):
    code, http_status, message = "QUOTE_STALE", 412, "Price is older than 30 minutes; re-quote needed."


class IdempotencyConflict(AppError):
    code, http_status, message = "IDEMPOTENCY_CONFLICT", 422, "Idempotency-Key reused with a different body."


class RateLimited(AppError):
    code, http_status, message = "RATE_LIMITED", 429, "Too many requests. Please retry shortly."


class SearchBusy(RateLimited):
    code, message = "SEARCH_BUSY", "Search queue busy, retry in a few seconds."


class QuotaExhausted(RateLimited):
    code, message = "QUOTA_EXHAUSTED", "Provider quota exhausted."


class ProviderUnavailable(AppError):
    code, http_status, message = "PROVIDER_UNAVAILABLE", 503, "Provider unavailable."


class NotReady(AppError):
    code, http_status, message = "NOT_READY", 503, "Service not ready."


def _rid(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def error_body(code: str, message: str, details: dict | None, request_id: str | None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id}}


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(
            error_body(exc.code, exc.message, exc.details, _rid(request)),
            status_code=exc.http_status,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        fields = [
            {"loc": [str(x) for x in e.get("loc", [])], "msg": e.get("msg"), "type": e.get("type")}
            for e in exc.errors()
        ]
        return JSONResponse(
            error_body("VALIDATION_ERROR", "Some fields are invalid.", {"fields": fields}, _rid(request)),
            status_code=400,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(
            error_body(code, str(exc.detail), None, _rid(request)), status_code=exc.status_code
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        import structlog

        structlog.get_logger().exception("unhandled_error", error_type=type(exc).__name__)
        return JSONResponse(error_body("INTERNAL", "Unexpected error.", None, _rid(request)), status_code=500)
