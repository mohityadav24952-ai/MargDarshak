# PROGRESS.md: resume checkpoint (2026-12-16, session 7)

Resume rule: read this file, then `CLAUDE.md`, `docs/DECISIONS.md` (D-020…D-028) and `USER_ACTION_CHECKLIST.md`.

Tooling:
- Verification builds: `NEXT_DIST_DIR=.next-verify pnpm build` then `NEXT_DIST_DIR=.next-verify npx playwright test` (never overwrite a running dev server's `.next`).
- `uv` is at `%APPDATA%\Python\Python314\Scripts`.
- pnpm 9 and Node 24 are installed; Playwright uses the installed Chrome.
- Offline config checks: `cd backend && uv run python scripts/check_config.py`; `cd frontend && pnpm check:config`.
- Windows: run uvicorn with `--reload` (or `--loop asyncio:SelectorEventLoop`); DB tests one process at a time (free session pooler).

## Phase status
| Area | Status |
|---|---|
| P0–P8 | Code complete, committed on `main` (not pushed) |
| Supabase main project | Live: migrations at 0002, loaders run, 17/17 policy chunks embedded (D-020, D-022) |
| Supabase test project | Connected via `TEST_DATABASE_URL`; DB-backed suite runs (D-022) |
| AI providers | Groq, Cloudflare Workers AI, Gemini configured and verified live; OpenRouter off by choice (no model) |
| Session 6: agentic backend (D-021, D-022) | Complete and verified; committed locally (not pushed) |
| UI: cinematic redesign (D-023) | Stages 0–11 built and verified (19/19 mocked e2e, lint, typecheck, build). Stages 0–5 committed (806ba18, eb36ae5); stages 6–11 **uncommitted, awaiting the user's approval** |
| Rahii 3D (D-023) | Mandatory, **on hold by the user (2026-12-15)**. No downloadable free model yet (see Rahii track). SVG fallback in use |
| P9 contingency | Not started |

## Session 7 (2026-12-16): all uncommitted, nothing pushed
- **D-026 waiting UX + latency:** `BusyNotice` work-in-progress panel (starting search, planning with real segment
  counts, booking, return trip, recovery); polling fixed for queued runs and OPEN recovery cases; `render.yaml`
  region Singapore; `Server-Timing` (app/db time, query count) + `db_ms`/`db_queries` in the request log. Measured
  from the laptop: one query costs 170-400 ms of database time and the app's own work ~5 ms (network distance).
- **D-027 live tracking + calendar:** OpenSky flight positions (anonymous; optional OAuth client), opt-in phone
  location for train/bus legs (client-only), connection-risk estimates, calendar panel (Google Calendar links,
  .ics with reminders) for genuinely confirmed tickets only.
- **D-028:** footer "Visuals" selector removed at the user's request.
- Still open from the user's questions: "exact ticket" handoff improvements (bus route pages, train ticket card)
  were proposed, not built; awaiting the user's go-ahead.

## Session 6 deliverables (D-021, D-022)
- Reasoning-model budgets; Cloudflare gpt-oss default; OpenRouter off without a model (D-021).
- Strict JSON schemas (Groq gpt-oss) with JSON-mode retry; Pydantic validation on every reply.
- Daily token caps per provider (`LLM_DAILY_TOKEN_BUDGETS_JSON`), next to unchanged call caps; call-cap override now merges per provider.
- Bounded read-only tool loop (`answer_about_results`): 4 session-scoped tools, ≤3 rounds, ≤3 calls/round, grounding guard, deterministic fallback; never Gemini; Cloudflare skipped for tools.
- Conversation memory: last 6 scrubbed messages for user-text tasks only.
- RAG: embeddings filled; time-band guard + band-matching retrieval promotion for refund rules.
- Test suite: provider keys blanked in tests; Supavisor `search_path` fix.
- Backend bugs found by the first DB run and fixed: idempotent POST errors → 500; recovery case opened outside the failure transaction; lost update on the derived journey status; runner wait loop under a frozen clock.

## Known limitations (session 6)
- Cloudflare tool calling disabled after a live failure; results questions use Groq, else the deterministic answer.
- Gemini's plain-text verification call timed out once (8 s task timeout); its JSON call worked. Fallback-only for system-fact tasks.
- Refund question at "2 hours before departure" returns passages (correct rule first) rather than a generated answer.
- A results question can use up to 4 Groq calls; DB suite takes ~10 min on the free pooler.

## Verification (session 6)
- Unit: 290 passed. Ruff check + format clean. OpenAPI unchanged (no API shape changes).
- DB-backed (test project): 32 passed, 0 failed, 0 skipped (28 original + 4 new). Leftover per-run schemas from interrupted runs dropped.
- Live (main DB, Demo Mode, synthetic text): Groq chat/JSON/strict schema/tool round-trip; Cloudflare chat/JSON/embeddings; Gemini JSON; planner conversation with memory, search, results Q&A via tools (grounded), policy answers for 4 time bands; fallback with Groq at 0 (Cloudflare + deterministic answers).

## Cinematic UI stage plan (prompts/UI2 §12; D-023)
| Stage | Status |
|---|---|
| 0 Audit | Done |
| 1 Design system: Night Route tokens, quality tiers, shell | Built (lint, typecheck, build pass); DESIGN.md Night Route section to add |
| 2 Home / planner: relief map (SVG + lazy 3D), planner form + chat tabs | Built; browser review by the user done; Rahii below target |
| 3 Search progress / agent activity | Built: `SearchActivity` (real segments by mode, one coarse combining step, engine counters for what was left out); replaces AgentActivity + SearchProgress |
| 4 Results / route comparison with map | Built: timetable-style `RouteCard` (times, +day mark, price, strip, chain, risk, reasons), segmented sort, switch, "Shown on map" link to the map |
| 5 Option detail / itinerary | Built: itinerary rail (legs, changes with engine buffer + risk, arrival), sticky trip summary + route map, "Continue to (demo) booking" |
| 6 Journeys and booking workspace | Built: journeys list (upcoming / past), workspace header with status and confirmed count, recovery and approval callouts, 3 numbered steps (travellers, bookings, history), ticket-style booking cards with facts and provenance, calendar + return trip card |
| 7 Live journey (real events only) | Built: `TripProgress` (by schedule and recorded booking events, labelled "Not live vehicle tracking"), per-leg phase, route map |
| 8 Train / flight / bus leg detail | Built: `LegDetails` disclosure in the itinerary; each attribute with its own provenance badge; lists fields the source did not provide |
| 9 Recovery | Built: "What happened" from the trigger, options with cost / fees / arrival change, Recommended only from the backend, approval warning for cancellations, resolved / abandoned states |
| 10 About / Demo | Built: About (how a plan is made, label meanings, Demo vs Live, privacy, sources and licences); Demo centre (scenario cards, two-step confirm before deleting demo journeys) |
| 11 Responsive, a11y, performance pass | Built: leftover ad-hoc styles moved to Night Route classes (mode switch dialog, policy drawer, chat, return date, hotels, notifications, mode tag, 404, error page); mobile nav wraps instead of hiding items; button glow removed; approval countdown no longer announced every second; desktop 1440 and mobile 390 screenshots reviewed for every screen |
| **R Rahii (D-024: SVG + CSS, pure engine; 3D dropped for now)** | **Step 1 done (2026-12-15):** pure engine in `frontend/components/rahii/engine/` (types, config, events, planner, arbiter, context, machine, speech, ambient, rng, index) + `frontend/tests/rahii-engine.test.mts` (25 tests, fake clock, seeded RNG) in `pnpm test:unit`. No screen, artwork or API changed; the current SVG companion is still what users see. Steps 2–8 to do: (2) character SVG parts + expression table, (3) CSS motion library + actor layers, (4) provider/store, slot, bubble, settings + `/rahii-preview` lab (dev only), (5) event lines added to `rahii.json` (existing 50 kept), (6) replace `MascotDialogue`/`Companion` per screen with bridges + e2e, (7) on user approval: remove panda/cat/picker/3D mascot code, (8) a11y + performance pass. Earlier 3D attempts (Meshy, Hunyuan, Tripo, Mint) are history in D-023. |

## Session 8 (2026-12-16): backend completion mission (uncommitted)
- Done: D-029 handoff card (train/bus/flight/hotel), search completes before the LLM explanation, phase timing,
  booking tests for partial failure, cancel failure and duplicate requests.
- Not done (usage limit): live provider verification (Ignav/SerpAPI/OpenSky), full-stack e2e (needs deploy),
  measured before/after search latency on the deployed stack, auth-dependent security items.

## Exact next task (session 7)
1. User review of D-026/D-027/D-028 in the browser; commit only on approval; never push.
2. User actions: read OpenSky's terms of use (our fetch got 403) before production; optionally create an OpenSky
   API client and set `OPENSKY_CLIENT_ID/SECRET`; on deploy, create the Render service from the Blueprint
   (Singapore) and set up an external keep-warm ping on `/api/v1/healthz`.
3. Not verified against the real OpenSky API (tests use a doc-shaped fixture and respx). First live check: a
   real IndiGo/Air India flight inside its window, compare with a public flight map.
4. Optional next feature (proposed, not approved): exact-ticket handoff (bus route search pages, train ticket card).

## Earlier next-task list (session 6)
1. Rahii step 2 (character SVG parts + expression table), only after the user approves moving on from step 1. Step 1 (engine + tests) is uncommitted; commit only on approval; never push.
2. Performance task (user brief received 2026-12-15): diagnosis had just started (git state checked; Supabase pooler is in ap-southeast-1; a dev server was on port 3000) when the user redirected to Rahii step 1. Not resumed; no performance change made.
3. Task 2 (latency, scalability, AWS) is a research report only; nothing from it is implemented.
4. Open decisions for the user: WebP/AVIF self-hosting; state-protected monument source; CAPTCHA for anonymous sign-in. (Decided: RECOVERING is canonical while a recovery case is open; D-022.)

## Verification (cinematic UI, 2026-12-15)
- `pnpm lint`, `pnpm typecheck`, `NEXT_DIST_DIR=.next-verify pnpm build`: pass. Unit (`pnpm test:unit`): pass.
- Mocked e2e (no backend): 19/19 passed: showcase (home, search, results, option detail), smoke, companion3d, and the new `e2e/workspace.spec.ts` (journeys list, booking workspace, recovery, About, Demo centre with delete confirm, 404, empty journeys) at 1440×900 and 390×844. Screenshots in `frontend/test-results/showcase/`.
- Not done: a run against the deployed backend; a screen-reader pass (keyboard and roles checked through the tests' role queries only).

## Blockers (all on the user)
No GitHub remote; not deployed.
