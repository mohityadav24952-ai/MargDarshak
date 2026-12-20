"""D-041: responses over ~1 KB are gzip-compressed; reference-data routes may be cached by browsers. No database needed."""

import inspect

from fastapi.testclient import TestClient

from app.api.routes import heritage, locations
from app.main import API_PREFIX, create_app


def test_large_json_is_gzipped() -> None:
    client = TestClient(create_app())
    big = client.get(f"{API_PREFIX}/openapi.json", headers={"Accept-Encoding": "gzip"})
    assert big.status_code == 200
    assert big.headers.get("content-encoding") == "gzip"


def test_reference_routes_set_cache_control() -> None:
    for fn in (locations.search, locations.detail, heritage.backdrops):
        assert 'response.headers["Cache-Control"] = "public, max-age=' in inspect.getsource(fn), fn.__name__


def test_httpx_request_urls_are_not_logged():
    """SerpApi takes its key as a query parameter; httpx logs request URLs at INFO (D-046)."""
    import logging

    from app.logging import configure_logging

    configure_logging()
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() >= logging.WARNING
