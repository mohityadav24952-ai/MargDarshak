# FINAL_HANDOVER.md (2026-12-14)

## 1. Overall status
**The code for every planned phase (P0–P8) has been written. None of it has been checked against a real database, and nothing is deployed.**

The project is blocked only on your manual setup work, in this order: Supabase, keys, GitHub, Render and Vercel (see `USER_ACTION_CHECKLIST.md`).

| Area | Code | Verified by | Not yet verified |
|---|---|---|---|
| P0/P1 foundation (config, sessions, Supabase JWT, rate limits, idempotency, 30-table schema + RLS, locations) | done | unit tests | DB/API tests (11 skipped), migration on Supabase |
| P2 discovery (flights Ignav→SerpApi, Datameet trains, road estimate, bus handoff, sim buses, registry, engine, search service/APIs, results + option UI) | done | unit tests (engine, providers, ranking, combine, facets) | 5 API tests (DDN→BLR ≥3 options, Live has zero simulated) |
| P3 booking (state machine, journeys, orchestrator, Saga + runner, approvals, sim supplier/ledger/faults, handoff, hotels, demo scenarios) | done | 22 booking-logic unit tests | 10 API tests (Saga, reconcile, approvals, restart) |
| P4 recovery (anchored search, lazy options, REBOOK/SHIFT_DAY/CANCEL_ALL, replacement, compensation ordering) | done | unit (anchored), part of booking tests | inside the P3 API tests |
| P5 intelligence (PII scrubber, LLM router, planner + recovery graphs, fallbacks, RAG, chat + policy UI) | done | unit tests (router, extraction goldens incl. Hinglish, planner graph, RAG, PII) | 2 API tests; live LLM/embedding calls (no keys) |
| P6 design system + Rahii | done | typecheck/lint/build, E2E smoke | visual review by you |
| P7 completeness (return trips, leg swap, itinerary + .ics, notifications, retention, MCP server, last-mile) | done | unit tests (swap, ics, retention, MCP, last-mile) | retention SQL on Postgres; MCP against a DB |
| P8 hardening/docs (CI incl. E2E job, render.yaml fix, CSP/headers, README, DEMO_SCRIPT, PRD) | done | Playwright smoke 4/4 | CI run (no GitHub remote yet), production smoke |

## 2. Completed features
- **Search:**
  - Multimodal search using templates T0/T1/T2.
  - Buffer-aware beam join, feasibility checks, Pareto ranking with labels and reason codes.
  - Facets, alternatives per leg, leg swap with whole-itinerary re-check.
- **Provenance:** every value carries a label, rendered only by `ProvenanceBadge`. Simulation is hatched and always shown with text.
- **Demo/Live isolation** at three levels:
  - the registry never builds sim adapters in Live Mode;
  - sim adapters refuse to run outside Demo Mode;
  - the DB check `simulated_only_in_demo`.
- **Booking:**
  - Per-leg booking in scarcity order.
  - Saga steps persisted before execution; kick-driven runner with lease, `recover()` on startup, lazy `process_due`.
  - Reconcile before any retry after a timeout or 5xx.
  - Approvals with payload hash and lazy expiry; price-increase approvals.
  - Handoff confirmation flow for IRCTC, bus sites and hotels.
- **Recovery:** cases opened on failure, options generated lazily, re-validated on choose, executed as a recovery Saga. Failed cancellations pause the Saga before any new booking, so nothing is paid twice.
- **Intelligence:**
  - Chat planning in English and Hinglish, with a regex/lexicon extractor that works with every LLM down.
  - Privacy routing: user text never goes to Gemini. PII is scrubbed before storage or any LLM call.
  - Policy assistant with hybrid retrieval and validated citations.
- **Design:** "Milestone" tokens and fonts, JourneyStrip, ticket-style booking cards, Rahii with 12 states on 5 screens.
- **Other:** itinerary and .ics (with "[Demo]" prefix), return trips, notifications, retention (once per IST day plus a purge script), read-only MCP server, last-mile cab suggestions.

## 3. Partially completed
- **DB-backed behaviour is unverified.** Repositories, the runner's `FOR UPDATE SKIP LOCKED` claim, retention SQL, the RAG SQL and demo scenarios are written to the schema but have never run against Postgres. Expect first-contact fixes when `TEST_DATABASE_URL` exists.
- **Live providers are unverified.** The Ignav and SerpApi adapters follow the public docs plus recorded fixtures (`tests/fixtures/*_docshape.json`). LLM model IDs are config defaults marked unverified (D-005).
- **Policy corpus** covers rail refunds, rail classes and the MargDarshak booking guide. Airline, bus and hotel policies are left for you (checklist 4.5), because writing them without the sources would mean inventing policy.
- **E2E:**
  - 4 mocked-API smoke journeys pass locally in Chrome and run in CI.
  - The full-stack spec (`e2e/live-stack.spec.ts`) is written but skipped until a backend and DB exist.
  - The blueprint's "five Playwright journeys against production" therefore needs step 10 of the checklist.

## 4. Remaining (Phase 9 contingency, not started)
In blueprint order:
- flexible dates;
- extra demo corridors;
- extra Rahii poses (12 states currently map onto 4 drawn poses, as §9 allows);
- a Duffel sandbox adapter.

Also: frontend component tests (there is no unit test runner on the frontend; coverage comes from typecheck plus E2E), and the 2-minute demo video (needs the deployed app).

## 5. Test results (this checkpoint)
- **Backend:** `uv run pytest -q` → **194 passed, 28 skipped**. All 28 skips are DB/API tests waiting for `TEST_DATABASE_URL`:
  - p1 foundation: 11
  - p2 search: 5
  - p3 booking: 10
  - p5 intelligence: 2
- **Backend lint:** `ruff check` clean; `ruff format --check` → 202 files formatted.
- **Frontend:** `pnpm lint`, `pnpm typecheck` and `pnpm build` clean.
- **E2E:** `pnpm exec playwright test e2e/smoke.spec.ts` → **4 passed** (Chrome, mocked API).
- **OpenAPI:** schema exported (40 paths) and frontend types regenerated. CI fails if either is stale.

## 6. Integration status
| Integration | Status |
|---|---|
| Supabase Postgres/Auth | Code ready (session pooler, JWKS + HS256, RLS lockdown). **Pending project** |
| Ignav / SerpApi | Adapters + quotas + cache ready; fixture-tested. **Pending keys** |
| Groq / Cloudflare / Gemini / OpenRouter | Router + providers ready; fallbacks tested; `scripts/verify_llm_providers.py` ready. **Pending keys** |
| Cloudflare embeddings | Ready (768-dim); ingest stores chunks without vectors until keys exist (FTS still works) |
| Datameet / OurAirports / OSM | Loaded by scripts from `backend/data/raw` (gitignored) |
| GitHub Actions | `ci.yml` (lint, unit, DB tests when secret set, OpenAPI/type staleness, key-leak grep, E2E) and `migrate.yml`. **Pending repo** |
| Render | `render.yaml` ready (health path fixed to `/api/v1/healthz`). **Pending account** |
| Vercel | Root `frontend/`, 3 public env vars. **Pending account** |

## 7. Known bugs and limitations
- First-run DB issues are likely: see §3. Run `uv run pytest tests/api -q` first and fix those failures before deploying.
- The train timetable is a 2016 snapshot. Times are labelled STATIC with the year, running days are "not verified", and booking is always an IRCTC handoff.
- Bus inventory in Live Mode is handoff-only: there is no licensed bus API, so facets are unavailable in Live Mode, with a note shown.
- Chat history shows placeholders such as `[PHONE]` where the user typed PII (D-013 trade-off).
- The LangGraph checkpointer is not used. Conversation state lives in our own tables (D-013).
- Supabase free pauses after 7 days of inactivity, and a keep-awake ping cannot prevent that (D-001).
- `pnpm build` takes about 2–3 minutes on this laptop.
- The Windows checkout shows CRLF/LF warnings on commit. These are harmless and git normalises the line endings.

## 8. Deployment readiness
**Ready, pending your accounts.** Once steps 1–9 of `USER_ACTION_CHECKLIST.md` are done:
- migrations and loaders can run;
- Render deploys from `render.yaml`;
- Vercel deploys `frontend/`.

Use step 10 as the go-live gate. No secrets are committed: `.env` files are gitignored, and CI greps the frontend bundle for key-like strings.

## 9. Where to resume
Read `PROGRESS.md`, then `docs/DECISIONS.md` (D-010…D-014 cover the latest work). Git history has one commit per phase slice on `main`; nothing has been pushed.
