<div align="center">

<img src="frontend/public/scenery/hero-journey.webp" alt="Illustration of a train and a plane crossing India" width="100%" />

# MargDarshak

**India is waiting. Find your way.**<br/>
An agentic multimodal travel planner for India: train, flight, bus and hotel stays planned as one journey,
with honest data labels on every price and time.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-Postgres%20%2B%20pgvector-3FCF8E?logo=supabase&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agents-1C3C3C)
![Licence](https://img.shields.io/badge/licence-MIT-D4A359)
![Tests](https://img.shields.io/badge/backend%20tests-415%20unit%20%2B%2058%20DB-2E7D32)
![MCP](https://img.shields.io/badge/MCP-read--only%20server-8A6D3B)

**🔗 Live demo:** [marg-darshak-gamma.vercel.app](https://marg-darshak-gamma.vercel.app)

[Highlights](#highlights) · [Screenshots](#screenshots) · [What's implemented](#what-is-implemented-and-tested) · [Architecture](#architecture-in-five-minutes) · [Run locally](#run-locally) · [Tests](#tests) · [Demo vs Live](#demo-vs-live) · [MCP](#connecting-the-mcp-server-claude-desktop--claude-code)

</div>

---

> **Status (December 2026):** live at [marg-darshak-gamma.vercel.app](https://marg-darshak-gamma.vercel.app): frontend on
> Vercel, backend on Render (`render.yaml`), data in Supabase (Postgres + pgvector). The backend uses Render's free plan,
> which sleeps when idle, so the first request after a quiet period can be slow. Live flight search (Ignav, SerpApi
> fallback) and live hotel prices (SerpApi Google Hotels) have been checked with real calls.

## Highlights

| | |
|---|---|
| **One journey, many modes** | Deterministic route engine combines trains, flights, buses and road legs with connection buffers, feasibility checks and Pareto ranking. |
| **Provenance on everything** | Every price, time and booking is labelled LIVE, CACHED, STATIC, ESTIMATED, SIMULATED, HANDOFF or UNAVAILABLE, all the way to the calendar file. |
| **Reliable booking** | Per-leg Saga with steps persisted before execution, idempotency keys on every write, compensation, and approval (payload hash) before cancelling a confirmed booking. |
| **Stays along the way** | Add hotel stays at the destination or any stop, with nights, guests and rooms; live hotel prices on request and labelled provider handoffs. |
| **Trip tools** | Trip progress by schedule, live aircraft position where available, device location kept on the device, Google Calendar links and `.ics` itineraries for confirmed tickets. |
| **Policy assistant** | RAG over MargDarshak's own policy summaries: pgvector + full-text search fused with reciprocal-rank fusion, with citations. |
| **Two looks** | *Minimalist* (an Indian travel journal) and *Cinematic* (espresso and warm brass), switchable on any page without losing state. |
| **Demo Mode** | Clearly marked simulated inventory to show booking, failures and recovery end to end; never shown in Live Mode. A guided Demo Centre runs four scripted failure scenarios (sold-out bus, operator cancellation, lost confirmation, price jump). |
| **Honest status** | A server-connection indicator next to the bell reports whether the backend answers, and the plan page shows real search progress while it works. |

## Screenshots

| 🏔️ Home (Cinematic look) | 📔 Home (Minimalist look) |
|---|---|
| ![Home page in the Cinematic look](docs/screenshots/home-cinematic.png) | ![Home page in the Minimalist look](docs/screenshots/home-minimalist.png) |
| **🧭 Ranked routes with provenance labels** | **⏳ Plan page while the search runs** |
| ![Dehradun to Bengaluru results: recommended and fastest routes, cached prices, route map](docs/screenshots/route-cards-cinematic.png) | ![Plan page loading state with search progress and skeletons](docs/screenshots/plan-loading-cinematic.png) |
| **🧪 Demo Centre scenarios and guide** | **🎫 Journey page** |
| ![Demo Centre with four failure scenarios and the how-to guide](docs/screenshots/demo-guide-cinematic.png) | ![Journey page with destination photo, bookings and trip progress](docs/screenshots/journey-cinematic.png) |

The home, Minimalist, routes, loading and Demo Centre screenshots come from the app running locally against its real
backend and database in Demo Mode (20 Dec 2026). The prices on the route cards are labelled **Cached**: real flight
prices stored from an earlier provider call. The journey screenshot comes from the mocked API used by the Playwright
tests, so the journey it shows is a test fixture, not a real booking.

## What is implemented and tested
| Area | What it does | Evidence |
|---|---|---|
| Route engine | Deterministic multimodal routes: templates, connection buffers, feasibility, Pareto ranking, last-mile | `backend/app/route_engine/`, unit tests |
| Booking | Per-leg Saga (steps persisted before execution), lease-based runner (`FOR UPDATE SKIP LOCKED`), idempotency keys on every write, compensation, approval with payload hash before cancelling a confirmed booking | `backend/app/booking/`, unit + DB-backed tests |
| Agents | LangGraph planner (8 nodes, conditional routing) and recovery-wording graph; bounded read-only tool loop (4 tools) with a grounding check | `backend/app/agents/` |
| LLM router | Groq → Cloudflare → Gemini/OpenRouter fallback chains, circuit breaker, daily call and token caps, Pydantic-validated JSON, user text never sent to Gemini | `backend/app/agents/llm/router.py` |
| Policy RAG | pgvector (HNSW) + Postgres full-text search fused with reciprocal-rank fusion, citations, time-band guard | `backend/app/rag/` |
| Hotels and stays | OpenStreetMap properties, SerpApi Google Hotels prices, stays saved as journey legs, provider handoff links | `backend/app/services/hotel_service.py`, `frontend/components/hotels/` |
| MCP | Read-only stdio MCP server, 6 tools | `backend/app/mcp_server/` |
| Frontend | Next.js 15 / React 19: planner, results, route detail, journeys and booking, tracking, calendar, recovery, destinations, Demo centre, About | `frontend/app/`, Playwright tests (mocked API) |

Last local runs (20 Dec 2026):
- Backend: 415 unit tests passed and 58 DB-backed integration/API tests passed against a Supabase test project; ruff clean.
- Frontend: lint, typecheck and production build pass; 78 unit tests passed.
- Playwright (mocked API): 25 passed and 13 skipped on the full run. The Rahii mascot is switched off by a feature flag (D-039), so its tests are skipped. Three tests timed out while a build ran in parallel; they passed when re-run on an idle machine.

Known limits: the train timetable is a 2016 open-data snapshot and train booking is an IRCTC handoff; bus inventory is simulated (Demo Mode only) or a handoff; hotel rooms are booked on the provider's site; OpenRouter is off until a free model is configured; the policy corpus is small (3 documents); SerpApi's free quota (shared by flights and hotels) is small.

## Tech stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async) + psycopg 3, Alembic, Pydantic v2, LangGraph, langchain-text-splitters, MCP Python SDK, httpx, structlog, PyJWT; pytest + respx, ruff, uv.
- **Data and AI:** Supabase Postgres with pgvector, pg_trgm and full-text search; Supabase Auth; Groq, Cloudflare Workers AI (chat + embeddings), Gemini.
- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS 4, TanStack Query, React Aria, openapi-fetch (generated types), Three.js, Motion; Playwright.

## Architecture in five minutes
```
Next.js (Vercel)  ──HTTPS + Idempotency-Key──▶  FastAPI (Render, 1 worker)  ──▶  Supabase Postgres (+pgvector, pg_trgm, Auth)
  TanStack Query, React Aria,                     routes → services → engines/repositories → adapters
  ProvenanceBadge, two looks                      │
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
cd frontend && pnpm test:unit                                  # content, mood/countdown, Rahii engine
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
