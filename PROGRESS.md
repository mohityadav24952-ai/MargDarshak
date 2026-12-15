# PROGRESS.md: resume checkpoint (2026-12-15, session 6)

Resume rule: read this file, then `CLAUDE.md`, `docs/DECISIONS.md` (D-020…D-022) and `USER_ACTION_CHECKLIST.md`.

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
| UI: cinematic redesign (D-023) | In progress: stages 0–5 built and verified (12/12 mocked e2e); 6–11 to do |
| Rahii 3D (D-023) | Mandatory deliverable; no matching model yet; route: free tier only (user, 2026-12-15), needs the user's browser sign-in |
| P9 contingency | Not started |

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
| 6 Journeys and booking workspace | To do |
| 7 Live journey (real events only) | To do |
| 8 Train / flight / bus leg detail | To do |
| 9 Recovery | To do |
| 10 About / Demo | To do |
| 11 Responsive, a11y, performance pass | To do |
| **R Rahii 3D (mandatory)** | R1 candidates evaluated: none match (D-023). R2 produce model from the character sheet on a free tier (Meshy free, CC BY 4.0; fallback open-licence image-to-3D). R3 rig + clips (idle breathing, blink, head turn, wave, point, excited, think, greet, celebrate, concerned). R4 integrate via existing Companion3D/manifest; pass mascot:check + companion3d e2e. R5 per-screen placement. |

## Exact next task
1. Continue the cinematic stage plan above (next: stage 6, journeys and booking workspace), and the Rahii track once the user picks a production route.
2. Open decisions for the user: GLB mascot models (D1–D6); WebP/AVIF self-hosting; state-protected monument source; CAPTCHA for anonymous sign-in. (Decided: RECOVERING is canonical while a recovery case is open; D-022.)

## Blockers (all on the user)
No GitHub remote; not deployed.
