# MargDarshak

An agentic multimodal travel planner for India: bus, train, flight and hotel. It does route planning across modes, per-leg booking orchestration with Saga-based failure recovery, a RAG policy assistant, a read-only MCP server, and the mascot **Rahii**. Every price, time and booking carries a provenance label (LIVE, CACHED, STATIC, ESTIMATED, SIMULATED, HANDOFF, UNAVAILABLE). Simulated inventory exists only in Demo Mode.

> **Status (December 2026):** code complete through Phase 8 and the cinematic UI. It runs locally against Supabase (Postgres + pgvector); the DB-backed test suite passes on a Supabase test project, and Groq, Cloudflare Workers AI and Gemini have been checked live. **It is not deployed yet** (Render + Vercel are configured in `render.yaml` but not set up), and CI has not run because the repository has just been published.

## What is implemented and tested
| Area | What it does | Evidence |
|---|---|---|
| Route engine | Deterministic multimodal routes: templates, connection buffers, feasibility, Pareto ranking, last-mile | `backend/app/route_engine/`, unit tests |
| Booking | Per-leg Saga (steps persisted before execution), lease-based runner (`FOR UPDATE SKIP LOCKED`), idempotency keys on every write, compensation, approval with payload hash before cancelling a confirmed booking | `backend/app/booking/`, unit + DB-backed tests |
| Agents | LangGraph planner (8 nodes, conditional routing) and recovery-wording graph; bounded read-only tool loop (4 tools) with a grounding check | `backend/app/agents/` |
| LLM router | Groq → Cloudflare → Gemini/OpenRouter fallback chains, circuit breaker, daily call and token caps, Pydantic-validated JSON, user text never sent to Gemini | `backend/app/agents/llm/router.py` |
| Policy RAG | pgvector (HNSW) + Postgres full-text search fused with reciprocal-rank fusion, citations, time-band guard | `backend/app/rag/` |
| MCP | Read-only stdio MCP server, 6 tools | `backend/app/mcp_server/` |
| Frontend | Next.js 15 / React 19: planner, search progress, results, route detail, journeys and booking, recovery, Demo centre, About | `frontend/app/`, Playwright tests (mocked API) |

Numbers: 43 API endpoints, 31 Postgres tables (RLS on all), about 290 backend unit tests and 32 DB-backed tests, Playwright browser tests.

Known limits: the train timetable is a 2016 open-data snapshot and train booking is an IRCTC handoff; bus and hotel-room inventory is simulated (Demo Mode only) or a handoff; flight adapters are tested against documented response shapes; OpenRouter is off until a free model is configured; the policy corpus is small (3 documents).

## Tech stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async) + psycopg 3, Alembic, Pydantic v2, LangGraph, langchain-text-splitters, MCP Python SDK, httpx, structlog, PyJWT; pytest + respx, ruff, uv.
- **Data and AI:** Supabase Postgres with pgvector, pg_trgm and full-text search; Supabase Auth; Groq, Cloudflare Workers AI (chat + embeddings), Gemini.
- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS 4, TanStack Query, React Aria, openapi-fetch (generated types), Three.js, Motion; Playwright.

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
- `CLAUDE.md`: the non-negotiable rules (this project was built with AI coding assistance under these rules).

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
cd frontend && pnpm test:unit                                  # content selector + Rahii engine
cd frontend && pnpm exec playwright test                       # uses installed Chrome; API mocked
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
claude mcp add margdarshak -- uv --directory <path-to-repo>/backend run python -m app.mcp_server.server
```
Claude Desktop (`claude_desktop_config.json`):
```json
{ "mcpServers": { "margdarshak": { "command": "uv",
  "args": ["--directory", "<path-to-repo>/backend", "run", "python", "-m", "app.mcp_server.server"] } } }
```

## Data and licences
- Datameet Indian railways (CC0, 2016 snapshot, shown as "Timetable snapshot (2016)").
- OurAirports (public domain).
- OpenStreetMap hotels (ODbL, © OpenStreetMap contributors).
- Natural Earth outline and shaded relief (public domain).
- Heritage photos are loaded from Wikimedia Commons and credited on screen with their licence.

Policy answers come from MargDarshak's own summaries of public rules. Raw policy pages are never committed. Full list: `docs/DATA_SOURCES.md`.

## Licence
Code: MIT (see `LICENSE`). Data and third-party assets keep their own licences, listed above and in `docs/DATA_SOURCES.md`.
