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
