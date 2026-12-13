# PROGRESS.md — resume checkpoint (2026-12-14, end of session 2)

Resume rule: read this file, then `CLAUDE.md` and `docs/DECISIONS.md`. Re-read only the blueprint section (`docs/ARCHITECTURE.md`) of the phase you're working on. Do not re-read the PDFs.

Tooling on this machine: `uv` is at `%APPDATA%\Python\Python314\Scripts` (in bash: `export PATH="$APPDATA/Python/Python314/Scripts:$PATH"`); pnpm 9 is global; uv manages Python 3.12; Node 24. Datasets are in `backend/data/raw/` (gitignored; source URLs are in docs/DATA_SOURCES.md and D-006).

## Realistic progress assessment (scope-weighted by §14 phase hours; 58 h planned, contingency excluded)
| Phase (planned h) | Done | Basis |
|---|---|---|
| P0 Setup (3) | ~70 % | Docs, datasets, seeds done; every credential-dependent Day-0 check is open |
| P1 Foundation (5.5) | ~80 % | Code complete; DB/API tests never run (no DB); not deployed |
| P2 Discovery (10) | ~40 % | Domain + route engine + flight adapters done; train/bus/sim providers, registry, engine orchestration, search service, APIs and the entire results/detail UI missing |
| P3–P8 (40) | 0 % | Not started |

- **Whole project: ~18 %** (≈ 10.5 of 58 h). This corrects the earlier ~22 %, which overstated P2.
- **Coding only: ~20 %** (backend ~25 %, since the route-engine core is dense and well tested; frontend ~8 %, shell only).
- **Verified: lower.** No line of DB-touching code has run against Postgres yet.
- **Working functionality:** sessions + Demo/Live switch + location autocomplete (code-complete, unverified on a DB); the route engine works end-to-end in unit tests but is not reachable through any API. A user cannot yet search, book or recover anything.
- **Major modules missing:** remaining P2 providers (Datameet trains, road estimate, bus handoff, simulated buses), provider registry and Demo isolation, engine orchestration, search service and APIs; P3 journeys, state machine, Saga runner, orchestrator, simulated supplier/ledger, faults, approvals, hotels; P4 recovery (anchored search, replacement, compensation); P5 LLM router, planner and recovery graphs, RAG, PII scrubber; P6 design system, all styled screens, Rahii; P7 return trips, leg swap, itinerary/.ics, notifications UI, retention, MCP server; P8 E2E, hardening, deployment, docs.

| Phase | Status |
|---|---|
| P0 setup/verification | DONE except credential-dependent Day-0 checks (D-005) |
| P1 foundation | CODE DONE. DB/API tests written but skipped (no Supabase); not deployed |
| P2 discovery | IN PROGRESS (~55 %): domain + route engine + flight providers done |
| P3–P9 | not started |

## Completed this session
**P0/P1:** docs (`CLAUDE.md` Supabase-amended, ARCHITECTURE, DESIGN-proposal (approved), CHANGELOG, DECISIONS D-001…D-008, DATA_SOURCES); backend core (config, db via Supabase session pooler, logging with PII redaction, errors §9.4, clock); security (token sessions + Supabase JWT/JWKS verification, rate limits, API idempotency); the 30-table ORM + migration 0001 (raw §7.2 DDL + RLS lockdown); routes health/sessions/locations; location ranking; loaders (locations, trains with the pass-through-stop filter, transfer times, OSM hotels); OpenAPI export; frontend shell (Next 15, Tailwind 4 neutral tokens, TanStack Query, Zustand, typed openapi-fetch client, Supabase anonymous auth, WakeGate, DemoBanner, ModeSwitchDialog, LocationCombobox, ModeTag, Error/Empty/Skeleton, landing and about pages); render.yaml; CI and migrate workflows.

**P2 so far:**
- `app/domain/`: enums, money, models (LegQuery/LegOption/Attr/Bus-/Train-/FlightAttributes/Itinerary/TripRequirements/RequirementsPatch), provenance (weakest-label, confidence, cache age).
- `app/route_engine/`: geo, buffers (incl. D-008 pairs), timetable (running days at origin, D-1/D-2), hubs, templates (T0/T1/T2; Haridwar→Delhi verified on real seed data), fares (ESTIMATED ranges), feasibility, combine (beam join; flexible legs backwards/forwards/merged; budget/deadline hard vs preference; overnight layover), scoring, ranking (post-filters, dedup + 60-min variants, Pareto, labels, snapshot-train-into-flight never Recommended, diversity, reason codes), facets.
- `app/providers/`: base (Capability, typed errors, request/result models), http, stores (Memory cache/quota for tests), cache (DbCache), quota (DbQuota; Ignav lifetime+daily, SerpApi monthly+hourly), flights/common, flights/ignav (per the public docs: POST /api/fares/one-way, X-Api-Key, market IN, booking-links), flights/serpapi (google_flights), flights/search (cache-first, ≤7 days, quota fallbacks and notes).

**Session 2 (P2 continued):**
- Flight tests: `tests/fixtures/*_docshape.json`, `tests/unit/providers/test_flights.py` (13 tests: cache-first, Ignav cap → SerpApi, both exhausted → UNAVAILABLE, timeouts, 5xx, >24 h amber, >7 d not served, booking links count quota + 6 h cache). Added `FlightSearch.booking_links`.
- `providers/trains/datameet.py` (Memory/DbTimetable, labels per D-010), `buses/road_estimate.py`, `buses/handoff.py`, `simulated/ledger.py` (read side), `simulated/bus_inventory.py` (deterministic sim_bus, Demo guard), `providers/registry.py` (for_search with lazy sim construction, mirror rows, `sync_providers_mirror`, registered as a startup hook).
- `tests/unit/providers/test_trains_buses_registry.py` (9 tests incl. test_sim_adapter_refuses_live, test_registry_excludes_sim_when_live).
- `route_engine/engine.py` WRITTEN BUT UNTESTED: RefData (cities, points, transfer_times, coords; egress), plan_lookups (later legs D and D+1), run_lookups (6 in flight, 40 lookups, 20 s budget, progress callback), beam join per template, metrics, ranking.
- DECISIONS D-010 records the P2 provider choices.

## Test results (last run, this checkpoint)
- backend: `uv run pytest -q` → **71 passed, 11 skipped** (skipped = DB/API tests). ruff check + format clean.
- frontend unchanged since P1 (typecheck/lint/build clean then).

## Exact next task
P2, continuing:
1. Unit tests for `route_engine/engine.py`: RefData built from `tests.helpers.reference_rows()` + a fake registry; DDN→BLR in Demo gives ≥3 ranked itineraries incl. sim bus; Live gives zero simulated; budget overflow → NOT_SEARCHED; failing provider → note, search continues. Fix whatever they expose.
2. `repositories` loader for RefData (cities, members, transfer_times); `services/requirements_service.py`, `search_service.py` (persisted run, heartbeat 2 s, interrupted detection, max 3 concurrent → 429 SEARCH_BUSY); schemas requirements/search/options; routes planner/searches/options (alternatives + facets, handoff-link incl. Ignav booking links); `scripts/warm_flight_cache.py`, `seed_demo.py` (providers mirror).
3. Frontend: SearchForm, SearchProgress, InterruptedRun, ResultsToolbar, RouteCard, LegChain, RiskChip, ProvenanceBadge + lib/provenance.ts, plan and option pages, LegTimeline, TransferGap, Flight/Train tables, BusOptionsList, FacetFilters, SimulatedGroup.
4. P2 API test (needs DB): ≥3 options DDN→BLR in Demo, zero simulated in Live.
5. P3 later: sim_bus QUOTE/BOOK/STATUS/CANCEL + ledger write side + `registry.for_booking` (D-010).

## Blockers
- No database: every DB/API/integration test is skipped (needs Supabase test project; see DECISIONS "Pending user actions").
- No provider/LLM keys: Day-0 checks pending (D-005).
- Not deployed: Render/Vercel need the user's accounts.
