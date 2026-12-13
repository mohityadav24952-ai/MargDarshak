# CLAUDE.md

## Project
MargDarshak is an agentic multimodal travel planner (bus, train, flight, hotel) with a booking orchestrator, Saga-based failure recovery, a RAG policy assistant, a read-only MCP server and the mascot Rahii. Monorepo: `backend/` (FastAPI, Python 3.12, uv) and `frontend/` (Next.js, TypeScript, pnpm). Hosting: Vercel (frontend), Render free web service (backend, 1 worker), **Supabase** Postgres + pgvector + Auth (replaces Neon, see DECISIONS D-001).

## Source documents (read before changing anything)
- `docs/ARCHITECTURE.md`: the authoritative blueprint. Section numbers below refer to it.
- `docs/DESIGN.md`: the approved visual system (exists from Phase 6; the approved proposal is `docs/DESIGN-proposal.md`).
- `docs/DECISIONS.md`: Day-0 findings, open-decision answers and every deviation. Read it before each phase; append to it whenever you decide something the blueprint does not specify.
- `docs/CHANGELOG-ARCHITECTURE.md`: why the blueprint looks the way it does.
- `PROGRESS.md`: current checkpoint; resume from its "Next task".

## Non-negotiable rules
1. **Never fabricate data.** No invented inventory, prices, availability, schedules, confirmations or provider capabilities. If a value is unknown, it is `UNAVAILABLE`.
2. **Provenance everywhere.** Every value carries LIVE, CACHED, STATIC, ESTIMATED, SIMULATED, HANDOFF or UNAVAILABLE, copied unchanged through options, journey legs, bookings, itinerary, recovery options, notifications and .ics. Labels are rendered only by `ProvenanceBadge`.
3. **Demo isolation.** Simulated adapters run only when `is_demo=True`. Live Mode never shows simulated inventory, prices or bookings. `is_demo` on search sessions and journeys is set at creation and never updated. Simulators write only `sim_ledger`, in their own transaction, never `bookings`.
4. **Deterministic core.** Route generation, feasibility, buffers, money, ranking, state transitions, Saga and compensation are plain code with tests. An LLM never changes booking state and never invents options.
5. **Approvals.** A CONFIRMED or DISRUPTED booking is cancelled only after an unexpired approval whose `payload_hash` matches. Ordinary first bookings need no approval row (the click is consent, recorded as an event).
6. **Render reliability.** Never assume an in-process task survives sleep, restart or deploy. Persist before executing; resume on startup and on the next request; evaluate time-based behaviour lazily from stored timestamps (`process_due`). No timers that must fire for correctness. The runner must issue no DB queries when nothing is due.
7. **Idempotency.** Every POST/PUT/PATCH requires `Idempotency-Key`; every supplier call uses the step's idempotency key; one active Saga per journey.
8. **Privacy.** Traveller names, phones, emails and ID numbers never reach an LLM, logs or analytics. User-written text never goes to Gemini's free tier (router flag `contains_user_text`). Embeddings use Cloudflare Workers AI.
9. **Legitimate access only.** No scraping, no private app APIs, no bypassing OTP, CAPTCHA, payment or identity checks. Train booking is IRCTC handoff.
10. **Free tiers and a light laptop.** No Docker, Redis, Celery, Kafka, Kubernetes, local models or local Postgres. Respect quota caps in config; tests use recorded fixtures and respx, never live quota.
11. **Copyright.** Raw policy pages stay in the gitignored `backend/data/policies_raw/`; commit only your own summaries or public government text.
12. **Supabase secrets.** The service-role key and JWT secret are backend-only. The frontend may hold only the publishable anon key. Every app table has RLS enabled with no policies.

## How to work
- Work phase by phase from §14. Start each phase by re-reading its section, its tests in §13.3 and DECISIONS.md.
- Build vertical slices: backend logic + API + functional UI + tests, then deploy. Keep the app deployable at the end of each phase.
- Follow the folder structure in §10 exactly. Respect each file's "must not contain" rule. Dependencies point inward: routes → services → engines/repositories → adapters; `domain` imports nothing from the app.
- When the blueprint is silent, choose the simplest option that keeps every rule above, and record it in DECISIONS.md (date, decision, reason, alternatives).
- Never remove or weaken a requirement to save time. If something must be cut, follow the cut order in §14.1, record it in DECISIONS.md and §15.7, and tell the user.
- Ask the user before changing a provider, adding paid services, changing the schema beyond the blueprint (+D-001), or deviating from DESIGN.md.
- Update PROGRESS.md at the end of each task group and before context or usage limits run out.

## Frontend rules
- Before writing any styled component (Phase 6 onward), list the installed Claude Code skills and read every UI/UX, frontend-design, accessibility and design-system skill. Follow them together with docs/DESIGN.md; record conflicts in DECISIONS.md and ask the user.
- Phases 1–5 use neutral token-based styling only (token names from DESIGN.md).
- No generic AI-dashboard UI: no purple/blue gradients, glassmorphism, glowing borders, identical card grids, oversized headings with empty space, emoji icons or decorative filler.
- Every screen has loading, empty and error states; every error shows what happened, what to do and the request ID.
- Accessibility: keyboard reachable, visible focus, ARIA patterns via React Aria, aria-live for status changes, provenance never by colour alone, prefers-reduced-motion respected.
- Rahii is one `<Rahii state>` instance per screen, driven by `useRahiiState`; SVG + Motion transforms only.

## Commands
```
# backend  (uv lives in %APPDATA%\Python\Python314\Scripts on this machine)
cd backend
uv sync
uv run uvicorn app.main:app --reload
uv run pytest tests/unit -q
uv run pytest tests/integration tests/api -q   # needs TEST_DATABASE_URL (Supabase test project)
uv run ruff check . && uv run ruff format --check .
uv run alembic upgrade head                    # uses DATABASE_URL_DIRECT
uv run python scripts/export_openapi.py        # writes ../frontend/openapi.json

# frontend
cd frontend
pnpm install
pnpm gen:api
pnpm dev
pnpm lint && pnpm typecheck && pnpm build
```

## Definition of done (every phase)
- The phase's files exist as listed in §14 and §10; nothing outside scope was added.
- The phase's tests from §13.3 pass locally; CI is green.
- OpenAPI schema and generated frontend types are up to date.
- The deployed app shows the phase's expected output, with correct provenance labels and Demo/Live behaviour.
- DECISIONS.md records any decision or deviation made during the phase.

## Never
- Never mark a booking confirmed without a supplier, sandbox, simulator or user-reported confirmation, and never hide which one it was.
- Never retry a book call after a timeout or 5xx without reconciling first.
- Never put secrets in the frontend, logs or commits.
- Never send traveller data to an LLM.
- Never show simulated data without the Simulation badge, or in Live Mode.
