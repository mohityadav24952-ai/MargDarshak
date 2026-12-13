"""Read-only MCP server over stdio (§3.7) for Claude Desktop / Claude Code. Separate entrypoint; the web app
never imports this module. Run: uv run python -m app.mcp_server.server  (needs DATABASE_URL).

Tools: search_locations, plan_journey, get_journey_option, get_journey_status, ask_policy,
list_demo_scenarios. All results keep their provenance labels; simulated data is labelled SIMULATED.
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.mcp_server import tools

INSTRUCTIONS = (
    "MargDarshak plans multimodal Indian journeys (bus, train, flight, hotel). Every price/time carries a provenance "
    "label (LIVE, CACHED, STATIC, ESTIMATED, SIMULATED, HANDOFF, UNAVAILABLE); report it with the value and never "
    "present SIMULATED data as real. These tools cannot book, cancel or pay."
)

server = MCPServer(name="margdarshak", instructions=INSTRUCTIONS, version="1.0")


@server.tool()
async def search_locations(query: str, limit: int = 8) -> dict:
    """Find cities, stations, airports and bus points by name (autocomplete)."""
    return await tools.search_locations(query, limit)


@server.tool()
async def plan_journey(
    origin_id: str, destination_id: str, depart_date: str, adults: int = 1, children: int = 0
) -> dict:
    """Search routes between two location ids (from search_locations) on a YYYY-MM-DD date. Demo Mode session."""
    return await tools.plan_journey(origin_id, destination_id, depart_date, adults, children)


@server.tool()
async def get_journey_option(option_id: str) -> dict:
    """Full detail of one ranked option: legs, connections, reasons and provenance."""
    return await tools.get_journey_option(option_id)


@server.tool()
async def get_journey_status(journey_id: str) -> dict:
    """Status of a journey created by this MCP session (legs, bookings, recovery)."""
    return await tools.get_journey_status(journey_id)


@server.tool()
async def ask_policy(question: str) -> dict:
    """Answer refund/cancellation/class questions from curated policy documents, with citations."""
    return await tools.ask_policy(question)


@server.tool()
async def list_demo_scenarios() -> dict:
    """List the packaged demo scenarios."""
    return await tools.list_demo_scenarios()


def main() -> None:
    from app.db import init_engine

    init_engine()
    server.run()


if __name__ == "__main__":
    main()
