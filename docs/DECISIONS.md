# DECISIONS.md — ADR log

Format: ID · date · decision · reason · alternatives. Section numbers refer to docs/ARCHITECTURE.md.

## D-001 · 2026-12-13 · Supabase replaces Neon (user decision)
**Decision.** Supabase is the managed platform: Postgres (+pgvector, pg_trgm), Auth, Storage where appropriate. FastAPI stays authoritative for all business logic, route planning, booking orchestration, Saga and recovery. SQLAlchemy 2 async + psycopg 3 + Alembic unchanged. No local Postgres.
- **Connections.** `DATABASE_URL` = Supabase *session pooler* (Supavisor, port 5432, IPv4). The direct host is IPv6-only on the free plan and Render has no IPv6 egress. `prepare_threshold=None` stays, so the transaction pooler (6543) would also work. App pool 5+2, checkpointer pool 2 (Supavisor session-mode client limit on free is ample). `DATABASE_URL_DIRECT` is used by Alembic (session pooler or direct URL).
- **Data API lockdown.** Supabase exposes `public` via PostgREST to the anon key. Migration 0001 enables RLS on every application table with no policies and revokes all privileges from `anon` and `authenticated`. The backend connects as the `postgres` owner role. Test: `test_rls_enabled_on_all_tables`.
- **Test databases.** Supabase free has no branching. `TEST_DATABASE_URL` points to a second free project ("margdarshak-test"). Each pytest run creates a unique schema `t_<random>`, builds the schema there and drops it at the end, so local and CI runs never collide (this replaces the Neon test-local/test-ci branches).
- **Auth.** Supabase Auth *anonymous sign-in* gives each browser a JWT. FastAPI verifies it (`security/supabase_auth.py`): JWKS from `{SUPABASE_URL}/auth/v1/.well-known/jwks.json` (ES256/RS256) and HS256 with `SUPABASE_JWT_SECRET` as a fallback; it checks `aud=authenticated`, `exp` and `iss`. `require_session` resolves a request to one `app_sessions` row through `Authorization: Bearer <jwt>` (row keyed by `user_id = sub`, created on first use, `demo_mode` default true) or through the blueprint's `X-Session-Token` (kept for MCP, tests and when Supabase Auth is not configured). Login stays optional and frictionless (anonymous). Demo flag, ownership and rate limits are unchanged.
- **Schema delta (beyond §7.2, user-authorised).** `app_sessions.token_hash` becomes nullable with `CHECK (token_hash IS NOT NULL OR user_id IS NOT NULL)`; partial unique index on `app_sessions(user_id) WHERE user_id IS NOT NULL`.
- **Storage.** Not needed by any v1 feature (no user uploads; policy raw copies must stay private and local per rule 11). Reserved; if used later, only server-side with the service-role key. `SUPABASE_SERVICE_ROLE_KEY` is backend-only and optional, and CI greps the frontend build for it.
- **Ops differences.** The free project pauses after 7 days without DB activity, and `/healthz` deliberately doesn't touch the DB, so a keep-awake ping won't prevent the pause (P8 note: wake the project before interviews). DB size limit is 500 MB (Neon 1 GB), so the retention policy matters. The "runner issues no queries when idle" rule is kept (good hygiene, and required by CLAUDE.md rule 6).
- **Env.** `SUPABASE_URL`, `SUPABASE_JWT_SECRET` (optional), `SUPABASE_JWT_AUDIENCE=authenticated`, `SUPABASE_SERVICE_ROLE_KEY` (optional, backend only); frontend `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` (publishable, safe because of the RLS lockdown). CSP `connect-src` includes the Supabase URL.
- **Alternatives.** Neon as blueprinted (user rejected); local Postgres (user rejected).

## D-002 · 2026-12-13 · Small blueprint inconsistencies resolved
- `Mode` enum gains `CAB` (present in the `journey_legs.mode` CHECK); used only for last-mile suggestion legs (§4.11), never searched.
- `RiskLevel` = SAFE | TIGHT | RISKY. Buffers yield SAFE/TIGHT, or infeasible (pruned). RISKY is assigned only to flexible-timing road legs offered in recovery (§6.9 B option c) and to itineraries whose margin rests on an ESTIMATED transfer below 30 min.
- Road-estimate bus legs (`road_estimate`, SEARCH only) carry `booking_mode=HANDOFF` with the URL from `bus_handoff`; `offer_provider_id=road_estimate`.
- `bookings.executor_provider_id` is null for HANDOFF bookings, so the handoff attempt row is created when the user opens the supplier site (`handoff/opened`).

## D-003 · 2026-12-13 · §16 open decisions (defaults adopted)
1. Simulated bus operators: **fictional** names with the "(demo)" suffix; real brands only as handoff destinations.
2. Demo corridors: Dehradun–Bengaluru via Delhi, Delhi–Mumbai, Bengaluru–Goa, Delhi–Jaipur, Mumbai–Pune.
3. Rahii: original SVG + Motion (already resolved).
4. Keep-awake ping: decide in P8 (see the D-001 pause note).
5. Dev OS: **Windows 11**; all scripts are cross-platform Python via `uv run`.
6. PRD: generate a short `docs/PRD.md` in P8.

## D-004 · 2026-12-13 · DESIGN.md proposal approved
The user approved the DESIGN.md proposal as written (`docs/DESIGN-proposal.md`). At Phase 6 it is reconciled with the installed design skills and committed as `docs/DESIGN.md`.

## D-005 · 2026-12-13 · Day-0 verification deferred (user decision)
No provider credentials yet. Built with recorded fixtures and respx mocks. **Pending Day-0 checks** (run `uv run python scripts/verify_llm_providers.py` once keys exist):
- [ ] Ignav: Indian domestic coverage (IndiGo/Air India/Akasa), card requirement, booking-link call cost
- [ ] SerpApi: free plan 250/month, 50/hour; Google Flights engine returns Indian domestic routes
- [ ] Groq: free tier without card, JSON mode per model, Zero Data Retention enabled, observed limits, smaller-model choice for extraction
- [ ] Cloudflare Workers AI: OpenAI-compatible chat, 768-dim embedding model ID (default `@cf/baai/bge-base-en-v1.5`, 768-dim, to be verified)
- [ ] Gemini: free tier for system-built text, no billing
- [ ] OpenRouter: free endpoints remaining under data-collection deny
- [ ] Supabase: anonymous sign-ins enabled; pgvector and pg_trgm available; session pooler URL
- [ ] Render / Vercel: free plan behaviour, preview hostname pattern for CORS
- [x] OurAirports / Datameet: downloaded and licences recorded in P1 (see DATA_SOURCES.md)
- [ ] Bus aggregator official search URL patterns (P2), map directions URL scheme (P7)

Until verified, model IDs come from `LLM_MODELS_JSON` defaults in config and are marked "unverified" in `/readyz`.

## D-006 · 2026-12-13 · Datameet timetable import rules
- Dataset: datameet/railways, last commit 2016-08-08, licence CC0. `dataset_version=datameet-railways@2016-08-08`, `timetable_year=2016`.
- **No running days in the dataset** → `trains.running_days = NULL` for every train, so every train leg shows "running days not verified", confidence 0.4 (§4.10). The badge reads "Timetable snapshot (2016)".
- Intermediate schedule rows with arrival == departure are pass-through timing points, not halts (e.g. 12018 lists QSR and DWO), so they're skipped. This leaves real halts only (12018: DDN, HW, RK, SRE, MOZ, MTC, GZB, NDLS).
- `day_offset = day − 1`, inferred from time rollover when `day` is missing.
- Station codes renamed after 2016 (PRYJ, VGLJ) do not exist in the dataset. Their old codes (ALD, JHS) are seeded instead.
- Stations are assigned to a seeded city when they are within 25 km of it (airports: 45 km), otherwise `city_id=NULL` (still searchable).
- `trains.classes` is derived from the dataset's class flags; fares remain distance-slab ESTIMATED (§4.10).

## D-007 · 2026-12-13 · Phase 1 details
- `POST /sessions` requires `Idempotency-Key` (rule 7), but there's no session yet to key `api_idempotency` on, so a retry simply creates another anonymous session (harmless; inactive sessions are purged after 14 days).
- `hub_rank` is set for 22 major cities in `cities.csv` (the blueprint says "≈ 40"). Every other seeded city with an airport or a major station still qualifies as an access hub (§4.3).
- City coordinates in `cities.csv` are approximate city-centre points (seed); station and airport coordinates come only from the datasets.
- Overpass hotel import (`fetch_osm_hotels.py`) covers the demo cities only, sequentially, with a 10 s pause between requests. It needs a DB, so it runs in the deployment sequence.
- Ruff: E501 is disabled because `ruff format` owns line length (110).
