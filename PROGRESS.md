# PROGRESS.md: resume checkpoint (2026-12-15, session 6)

Resume rule: read this file, then `CLAUDE.md`, `docs/DECISIONS.md` (D-020…D-022) and `USER_ACTION_CHECKLIST.md`.

Tooling:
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
| UI / mascot work | Frozen by the user until the backend is approved; then one section at a time |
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

## Exact next task
1. Wait for the user's instruction to start the UI phase: frontend work one section at a time (no full redesign).
2. Open decisions for the user: GLB mascot models (D1–D6); WebP/AVIF self-hosting; state-protected monument source; CAPTCHA for anonymous sign-in. (Decided: RECOVERING is canonical while a recovery case is open; D-022.)

## Blockers (all on the user)
No GitHub remote; not deployed.
