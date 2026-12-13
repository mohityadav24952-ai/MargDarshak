# PROGRESS.md — resume checkpoint (2026-12-14, session 3)

Resume rule: read this file, then `CLAUDE.md`, `docs/DECISIONS.md` (D-010…D-013 cover this session) and `USER_ACTION_CHECKLIST.md`. Re-read only the blueprint section (`docs/ARCHITECTURE.md` §14.x) of the phase you work on.

Tooling: `uv` is at `%APPDATA%\Python\Python314\Scripts` (bash: `export PATH="$APPDATA/Python/Python314/Scripts:$PATH"`); pnpm 9 global; Node 24. `pnpm build` takes ~2–3 min (run it in the background).

## Phase status
| Phase | Status |
|---|---|
| P0 setup | Done except credential-dependent Day-0 checks (D-005) |
| P1 foundation | Code done; DB/API tests written, skipped (no Supabase) |
| P2 discovery | Code done: providers, registry, engine, search service/APIs, results + option-detail UI, demo seed/warm scripts |
| P3 booking | Code done: state machine, journeys, orchestrator, Saga steps + kick-driven runner (claim/lease/recover), approvals (hash + lazy expiry), process_due, sim supplier/bus/rooms + ledger + faults, handoff flow, hotels, demo scenarios, booking workspace UI |
| P4 recovery | Code done: anchored search, recovery cases (lazy options, attach), REBOOK/SHIFT_DAY/CANCEL_ALL, re-validation, leg replacement, compensation ordering (CANCEL_FAIL pauses before new bookings), recovery UI |
| P5 intelligence | Code done (frontend build pending verification at time of writing): PII scrubber, LLM router (privacy routing, circuit, budgets, cache), planner graph + fallbacks (Hinglish), recovery wording graph, RAG (chunking, Cloudflare embeddings, hybrid RRF retriever, guard, grounded answers), ingest script + 3 policy summaries, chat + policy drawer UI |
| P6 design system + Rahii | NOT STARTED (no UI/design skills are installed — record in DECISIONS when starting) |
| P7 extras | Partly: itinerary JSON + .ics, return planning, notifications done; leg swap, retention purge, MCP server not started |
| P8 hardening/deploy/docs | NOT STARTED: E2E, deployment configs review, FINAL_HANDOVER.md, USER_ACTION_CHECKLIST.md |

## Verification level
- Unit tests: `uv run pytest -q` → **186 passed, 28 skipped** (skipped = every DB/API test: needs `TEST_DATABASE_URL`).
- No DB-touching code (repositories, Saga runner, orchestrator, demo scenarios, RAG retrieval SQL) has run against Postgres yet. Expect fixes when the Supabase test project exists: run `uv run pytest tests/api -q` first.
- Frontend: typecheck/lint/build clean at commit 3e9ec76 (P3/P4 UI).

## Exact next task
1. Confirm the P5 frontend build passed, commit P5.
2. P6: list skills (none UI-related installed → note in DECISIONS), write `docs/DESIGN.md` from the approved `docs/DESIGN-proposal.md`, `styles/tokens.css`, restyle shared components, Rahii SVG poses + `useRahiiState`, responsive + a11y pass.
3. P7: leg swap (`POST /options/{id}/swap-leg`), retention purge in process_due style, MCP server (`app/mcp_server/server.py`, read-only tools).
4. P8: deployment config review (render.yaml, Vercel env), README/docs, `FINAL_HANDOVER.md`, `USER_ACTION_CHECKLIST.md`.

## Blockers (all need the user — see USER_ACTION_CHECKLIST.md)
- No Supabase project → DB/API tests skipped, migrations not applied.
- No provider/LLM keys → live flights, LLMs, embeddings untested (fallbacks are tested).
- Not deployed.
