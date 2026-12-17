"""MCP server: read-only tool set, separate entrypoint (§3.7)."""

import subprocess
import sys

from app.mcp_server.server import server


async def test_tools_are_read_only():
    names = {t.name for t in await server.list_tools()}
    assert names == {
        "search_locations",
        "plan_journey",
        "get_journey_option",
        "get_journey_status",
        "ask_policy",
        "list_demo_scenarios",
    }
    assert not any(w in n for n in names for w in ("book", "cancel", "pay", "approve"))


def test_web_app_never_imports_mcp_server():
    code = "import sys; import app.main; app.main.create_app(); print(any(m.startswith('app.mcp_server') for m in sys.modules))"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


# ---- through the MCP protocol (in-memory client), no database: tools patched where they touch it


async def test_client_lists_tools_with_typed_input_schemas():
    from mcp.client import Client

    async with Client(server) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    plan = tools["plan_journey"].input_schema
    assert set(plan["required"]) == {"origin_id", "destination_id", "depart_date"}
    assert plan["properties"]["adults"]["type"] == "integer"
    assert tools["ask_policy"].input_schema["properties"]["question"]["type"] == "string"


async def test_client_invokes_a_tool_and_gets_structured_json(monkeypatch):
    import json

    from mcp.client import Client

    from app.mcp_server import tools as t
    from app.services import demo_service

    class Scope:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *a):
            return False

    async def fake_list(db):
        return [{"id": "sold_out", "title": "Sold out", "is_demo": True}]

    monkeypatch.setattr(t, "session_scope", lambda: Scope())
    monkeypatch.setattr(demo_service, "list_scenarios", fake_list)
    async with Client(server) as c:
        res = await c.call_tool("list_demo_scenarios", {})
    assert not res.is_error
    body = res.structured_content or json.loads(res.content[0].text)
    assert body["scenarios"][0]["id"] == "sold_out"


async def test_invalid_arguments_are_rejected_by_schema_validation():
    from mcp.client import Client

    async with Client(server) as c:
        res = await c.call_tool("plan_journey", {"origin_id": "city:jaipur"})  # missing required fields
    assert res.is_error


async def test_tool_errors_come_back_as_structured_errors_not_crashes(monkeypatch):
    from app.mcp_server import tools as t
    from app.security.rate_limit import reset_buckets

    reset_buckets()
    assert (await t.get_journey_option("not-a-uuid"))["error"]["code"] == "VALIDATION_ERROR"
    assert (await t.search_locations("   "))["error"]["code"] == "VALIDATION_ERROR"
    assert (await t.ask_policy(""))["error"]["code"] == "VALIDATION_ERROR"
    bad = await t.plan_journey("city:a", "city:b", "2026-13-40")
    assert bad["error"]["code"] == "VALIDATION_ERROR"

    def boom():
        raise RuntimeError("db password=hunter2 in message")

    monkeypatch.setattr(t, "session_scope", boom)
    out = await t.list_demo_scenarios()
    assert out["error"]["code"] == "INTERNAL" and "hunter2" not in str(out)


async def test_rate_limit_is_reported_as_an_error(monkeypatch):
    from app.mcp_server import tools as t
    from app.security.rate_limit import reset_buckets

    reset_buckets()
    monkeypatch.setattr(t, "MCP_CALLS_PER_MINUTE", 1)
    await t.get_journey_option("x")
    out = await t.get_journey_option("x")
    assert out["error"]["code"] == "RATE_LIMITED"
