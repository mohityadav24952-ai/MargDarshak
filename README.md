# MargDarshak

An agentic multimodal travel planner for India: bus, train, flight and hotel. It does route planning across modes, per-leg booking orchestration with Saga-based failure recovery, a RAG policy assistant, a read-only MCP server, and the mascot **Rahii**. Every price, time and booking carries a provenance label (LIVE, CACHED, STATIC, ESTIMATED, SIMULATED, HANDOFF, UNAVAILABLE). Simulated inventory exists only in Demo Mode.

> Status: code complete through Phase 8, but **not yet connected to Supabase or deployed**. See `FINAL_HANDOVER.md` and `USER_ACTION_CHECKLIST.md`.

## Architecture in five minutes
```
Next.js (Vercel)  ──HTTPS + Idempotency-Key──▶  FastAPI (Render, 1 worker)  ──▶  Supabase Postgres (+pgvector, pg_trgm, Auth)
  TanStack Query, React Aria,                     routes → services → engines/repositories → adapters
  ProvenanceBadge, Rahii                          │
                                                  ├─ route_engine/   deterministic: templates T0/T1/T2, buffers, beam join,
                                                  │                  feasibility, scoring, Pareto ranking, anchored search, last-mile
                                                  ├─ providers/      Ignav → SerpApi flights (cache-first, quota-capped), Datameet
                                                  │                  timetable trains (STATIC 2016), road estimate, bus handoff,
                                                  │                  simulated bus/rooms/supplier (Demo only, own sim_ledger)
                                                  ├─ booking/        state machine, Saga (steps persisted before execution),
                                                  │                  kick-driven runner with lease + reconcile, approvals (payload hash)
                                                  ├─ services/       search, journeys, recovery (lazy options), due (process_due),
                                                  │                  retention, hotels, demo scenarios, itinerary/.ics
                                                  ├─ agents/         LLM router (privacy routing, circuit, budgets, cache),
                                                  │                  planner + recovery-wording graphs, deterministic fallbacks
                                                  ├─ rag/            chunking, Cloudflare embeddings, hybrid FTS+vector RRF, citations
                                                  └─ mcp_server/     read-only stdio MCP server (separate entrypoint)
```
Four boundaries are never crossed:
- LLMs never touch booking state.
- Simulated data never leaves Demo Mode.
- Providers never decide routes.
- Nothing critical lives only in memory. Render can sleep or redeploy mid-Saga: steps are persisted first, resumed at startup and on the next request, and timed behaviour is evaluated lazily from stored timestamps.

Authoritative documents:
- `docs/ARCHITECTURE.md`: the blueprint.
- `docs/DESIGN.md`: the visual system.
- `docs/DECISIONS.md`: every deviation and decision.
- `docs/DATA_SOURCES.md`: attributions.
- `CLAUDE.md`: the non-negotiable rules.

## Run locally
Backend (Python 3.12 via uv). Fill `backend/.env` from `backend/.env.example` first:
```
cd backend
uv sync
uv run alembic upgrade head                 # needs DATABASE_URL_DIRECT
uv run python scripts/load_locations.py && uv run python scripts/load_trains.py
uv run python scripts/build_transfer_times.py && uv run python scripts/seed_demo.py
uv run python scripts/ingest_policies.py
uv run uvicorn app.main:app --reload
```
Frontend (pnpm). Copy `frontend/.env.local.example` to `.env.local` first:
```
cd frontend
pnpm install
pnpm dev
```

## Tests
```
cd backend && uv run pytest -q              # unit tests; DB/API tests run when TEST_DATABASE_URL is set
cd backend && uv run ruff check . && uv run ruff format --check .
cd frontend && pnpm lint && pnpm typecheck && pnpm build
cd frontend && pnpm exec playwright test e2e/smoke.spec.ts   # uses installed Chrome; API mocked
```

## Demo vs Live
- **Demo Mode** (the default) adds clearly hatched "Simulation" inventory: fictional "(demo)" bus operators, hotel rooms and a simulated supplier. With these, booking, failure injection and recovery can be shown end to end. No real ticket is ever issued.
- **Live Mode** shows only real, cached, estimated and book-on-site data. Trains are always handed off to IRCTC, buses and hotels to partner sites.

## Connecting the MCP server (Claude Desktop / Claude Code)
The MCP server is read-only:
- **Tools:** `search_locations`, `plan_journey`, `get_journey_option`, `get_journey_status`, `ask_policy`, `list_demo_scenarios`.
- **No booking tools:** it can't book, cancel or pay.
- **Session:** it uses its own Demo Mode session and needs `DATABASE_URL` in `backend/.env`.

Claude Code:
```
claude mcp add margdarshak -- uv --directory C:/MargDarshak/backend run python -m app.mcp_server.server
```
Claude Desktop (`claude_desktop_config.json`):
```json
{ "mcpServers": { "margdarshak": { "command": "uv",
  "args": ["--directory", "C:/MargDarshak/backend", "run", "python", "-m", "app.mcp_server.server"] } } }
```

## Data and licences
- Datameet Indian railways (CC0, 2016 snapshot, shown as "Timetable snapshot (2016)").
- OurAirports (public domain).
- OpenStreetMap hotels (ODbL, © OpenStreetMap contributors).

Policy answers come from MargDarshak's own summaries of public rules. Raw policy pages are never committed. Full list: `docs/DATA_SOURCES.md`.
