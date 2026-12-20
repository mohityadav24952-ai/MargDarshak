"""structlog JSON config + PII redaction processor (§9.2)."""

from __future__ import annotations

import logging
import re
import sys

import structlog

REDACT_KEY = re.compile(
    r"(full_name|name_of|phone|email|token|api_key|secret|password|authorization|"
    r"passport|aadhaar|pan_number|id_number)",
    re.I,
)


def redact_value(key: str, value):
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if REDACT_KEY.search(str(k)) else redact_value(k, v)) for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_value(key, v) for v in value]
    return value


def redaction_processor(_logger, _name, event_dict):
    for k in list(event_dict.keys()):
        if k == "event":
            continue
        if REDACT_KEY.search(k):
            event_dict[k] = "[REDACTED]"
        else:
            event_dict[k] = redact_value(k, event_dict[k])
    return event_dict


def configure_logging(json_logs: bool = True) -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=logging.INFO)
    # httpx/httpcore log every request URL at INFO, and some providers take the API key as a query parameter
    # (SerpApi): keep them at WARNING so no key reaches stdout or the host's log store (D-046).
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redaction_processor,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )
