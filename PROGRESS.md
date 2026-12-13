# PROGRESS.md — resume checkpoint

Resume rule: read this file, then `CLAUDE.md` and `docs/DECISIONS.md`. Re-read only the blueprint section (`docs/ARCHITECTURE.md`) of the phase you're working on. Do not re-read the PDFs.

Tooling on this machine: `uv` is at `%APPDATA%\Python\Python314\Scripts` (in bash: `export PATH="$APPDATA/Python/Python314/Scripts:$PATH"`); pnpm 9 is global; uv manages Python 3.12; Node 24. Datasets are in `backend/data/raw/` (gitignored; re-download commands are in D-006 and DATA_SOURCES.md).

## Status by phase
| Phase | Status |
|---|---|
| P0 setup/verification | DONE except credential-dependent Day-0 checks (D-005 list) |
| P1 foundation | CODE DONE; DB/API tests written but skipped (no Supabase yet); not deployed (needs user accounts) |
| P2 discovery | NEXT |
| P3–P9 | not started |

## P0/P1 completed
- Docs: `CLAUDE.md` (Supabase-amended), `docs/ARCHITECTURE.md` (blueprint export), `docs/DESIGN-proposal.md` (approved), `docs/CHANGELOG-ARCHITECTURE.md`, `docs/DECISIONS.md` (D-001…D-007), `docs/DATA_SOURCES.md`.
- Backend: config, db (Supabase session pooler), logging (PII redaction), errors (§9.4), clock, security (sessions + Supabase JWT, rate limits, idempotency), the 30-table ORM, migration 0001 (raw §7.2 DDL + D-001 RLS lockdown), routes health/sessions/locations, location ranking/resolution, loaders (`load_locations`, `load_trains`, `build_transfer_times`, `fetch_osm_hotels`), `export_openapi`.
- Frontend: Next 15 + Tailwind 4 tokens (neutral), TanStack Query, Zustand store, openapi-fetch client (auth/idempotency/error mapping), Supabase anonymous auth (optional), WakeGate, DemoBanner, ModeSwitchDialog, LocationCombobox, ModeTag, Error/Empty/Skeleton, landing and about pages.
- Ops: `render.yaml`, `.github/workflows/ci.yml` and `migrate.yml`, `.env.example` files.

## Test results (last run)
- backend `uv run pytest -q`: 12 passed, 11 skipped (DB/API tests skip without TEST_DATABASE_URL). Ruff check and format are clean.
- frontend: `pnpm typecheck`, `pnpm lint` and `pnpm build` are clean.

## Blockers / pending user actions
See "MY ACTION ITEMS" in the last session summary. In short: Supabase prod and test projects, API keys, Render/Vercel deploy, GitHub remote.

## Exact next task
P2 (§14.4): `domain/enums.py`, `models.py`, `provenance.py`, `money.py` → `route_engine/buffers.py` + tests → hubs/templates/timetable + tests → providers (base, registry, cache, quota, ignav, serpapi, datameet, road_estimate, bus handoff, sim bus_inventory, ledger read) with fixtures → combine (flexible legs) + feasibility → scoring/ranking/facets → engine → search_service (persisted run + heartbeat) → schemas and routes planner/searches/options → frontend results/detail UI.
