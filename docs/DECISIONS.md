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

## D-008 · 2026-12-13 · Buffer pairs not covered by the §4.7 table
- Flight → flight: deplane 45 (60 with checked bags) + transfer + 120 (airport rule for the departing flight). The legs are separate tickets.
- Train → bus: 30 + transfer. Bus → bus (incl. road estimates): 60 + transfer (road variance).
- Any other uncovered pair: 60 + transfer.
- Domain models are Pydantic (frozen) rather than dataclasses, for lossless JSON snapshots into `journey_options.legs` / `journey_legs.offer_snapshot`; `Itinerary` stays a dataclass.

## D-009 · 2026-12-13 · Pending / provisional choices (to confirm or revisit)
- Train fare distance: the dataset has no per-stop distance, so the plan is great-circle × 1.25 rail factor for the ESTIMATED class fare (to be implemented in P2 datameet adapter).
- Bus handoff URLs: aggregator home pages until official search-URL patterns are verified (Day-0 item).
- Ignav prices are used only when the response currency is INR (`market: "IN"`); any other currency → price UNAVAILABLE (no FX conversion invented).
- Ruff ignores UP046 (Pydantic generic models need `Generic[T]`).
- Test fixtures for providers are built from the public documentation's response shapes and are named `*_docshape.json`. They are not recordings of live calls; replace with real recordings after Day-0 verification.

## D-010 · 2026-12-14 · P2 provider details
- Train distance (resolves D-009 #1): use per-stop `distance_km` difference when both stops have it, else great-circle × 1.25 rail factor. Unknown distance → price UNAVAILABLE (no guess).
- Train option labels: schedule STATIC with note "Timetable snapshot (<year>)", price ESTIMATED (source `fares`), availability UNAVAILABLE ("check availability on IRCTC"), booking HANDOFF to `https://www.irctc.co.in/nget/train-search`.
- Bus handoff: redBus and AbhiBus home pages (real brands only as handoff destinations, D-003 #1) until search-URL patterns are verified.
- Road estimate option: `depart_at=None`, every BusAttributes field UNAVAILABLE, service name says "estimate, timing flexible"; uses the city's first `busp:` point when known.
- sim_bus corridors are used in both directions (so "Plan return" also has demo buses). The generator also pre-sells 10–60 % of seats in the base inventory; confirmed, uncancelled sim_ledger BOOK rows (payload `service_id`, `passengers`) then take free seats in order.
- sim_bus declares only SEARCH in P2; QUOTE/AVAILABILITY/BOOK/STATUS/CANCEL/REFUND_INFO are added with `simulated/supplier.py` in P3, so the providers mirror never advertises an unimplemented capability. `registry.for_booking` likewise lands in P3.
- Ignav booking-link fetches go through `FlightSearch.booking_links`: cache 6 h, then one quota unit; quota exhausted → `QuotaExhausted` (the API shows the aggregator/Google Flights handoff instead).
- The registry exposes flights as one `FlightSearch` searcher (id `flights`) wrapping Ignav and SerpApi; the providers mirror lists the underlying adapters.

## D-011 · 2026-12-14 · P2 search service and API details
- Search runs use the DDL statuses (`running` → `completed` | `failed`); a stale heartbeat (> 60 s) is reported as `failed` with `error="interrupted"` and `interrupted=true` in `GET /searches/{id}`.
- Search-session status stays within the DDL set: `collecting` (missing fields or conflicts), `ready`, `searching`, `results`, `failed`. Conflicts are reported in `RequirementsState.status="conflict"` only (API field, not stored).
- Per-leg alternatives are recomputed on demand through the registry (cache-first flights, local timetable, deterministic sim buses) instead of storing every segment's options in the run, which would be several MB of seat maps per run.
- `JourneyOption.legs` stores `[{seq, leg (LegOption JSON), transfer_after, egress_min}]`; `arrive_city_centre_at` is derived from the last leg's `egress_min`.
- A picked station/airport/bus point searches from its city (`city_id`); a place without a city fails the run with a clear error rather than guessing.
- When Ignav booking links are unavailable (quota or error), the handoff falls back to a Google Flights search URL for the same route and date, with a note.
- `LegOption.offer_id` (domain field, not a DB column) carries the Ignav `ignav_id` for on-demand booking links.
- The search explanation is a deterministic sentence until the LLM wording lands (P5).
- Frontend: `TripRequirementsInput = Partial<TripRequirements>` for request bodies (server defaults fill omitted fields).

## Pending user actions (superseded by USER_ACTION_CHECKLIST.md, 2026-12-14)
| # | Action | Why | Needed by |
|---|---|---|---|
| U1 | Create Supabase **prod** project; enable `vector` + `pg_trgm`; enable Anonymous sign-ins; put the session-pooler URL in `backend/.env` as `DATABASE_URL` and `DATABASE_URL_DIRECT`, plus `SUPABASE_URL`, `SUPABASE_JWT_SECRET` (or rely on JWKS) | migrations, loaders, real runs | now (blocks every DB test and deploy) |
| U2 | Create a second free Supabase project for tests and set `TEST_DATABASE_URL` (local `.env` + GitHub secret) | 11+ DB/API tests are skipped; P3 Saga/concurrency tests depend on it | before P3 |
| U3 | (Optional) allow PGlite (WASM Postgres via npm, test-only, nothing installed system-wide) as a stopgap test DB until U2 exists | lets DB tests run now | answer anytime |
| U4 | API keys: Ignav, SerpApi, Groq (enable Zero Data Retention), Cloudflare (account id + token), Gemini, OpenRouter → `backend/.env` | Day-0 verification (D-005), live flights, P5 LLM features | Ignav/SerpApi by end of P2; LLM keys by P5 |
| U5 | Create a GitHub repo and push (`git remote add origin …`); add secrets `TEST_DATABASE_URL`, `DATABASE_URL_DIRECT` | CI and migrate workflows | before deploy |
| U6 | Render web service from `render.yaml` and Vercel project (root `frontend/`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`); then send me the URLs for CORS | phase DoD "deployed" | after U1 |
| U7 | Confirm or adjust: the 5 demo corridors (D-003) and the fictional operator names (`data/seeds/sim_operators.yaml`) | demo content | before P3 demo scenarios |
| U8 | Decide the keep-awake ping (D-003 #4); note that Supabase free pauses after 7 days of DB inactivity | interview readiness | P8 |

## D-012 — P3/P4 booking core, Saga runner, recovery (2026-12-14)
- **Demo booking modes**: in a demo journey every leg except road estimates is `booking_mode=SIMULATED` (real cached flights and timetable trains are booked through `sim_supplier`, labelled "Demo booking, no ticket issued", the offer keeps its real provenance and `price_basis` keeps the cached price + fetch date). Live journeys are all `HANDOFF`. The DB check `simulated_only_in_demo` enforces the same rule.
- **Step phases are separate short transactions** (prepare → adapter call → apply). The adapter call never runs inside an open transaction. Timeouts/5xx/unknown errors → `RECONCILING` with backoff 2/5/15 s (+≤20 % jitter); exhausted → leg `AWAITING_EXTERNAL_CONFIRMATION` and step `NEEDS_ATTENTION`. 429/connection-refused before send → retried twice with the same key (5 s, 20 s).
- **Saga status rule**: failed BOOK step → `RECOVERY_NEEDED` (pending steps skipped); a failed cancellation, a waiting approval or a non-handoff `NEEDS_ATTENTION` step pauses the Saga with later steps kept `PENDING`. Handoff steps (`result.handoff=true`) never block. A manual "retry cancellation" inside a paused Saga re-arms the failed step in place (same key — cancel is idempotent), so replacement bookings behind it run only after the cancellation succeeds (§6.9 step 6).
- **Leg replacement** happens at the start of the replacement's BOOK step and only if the old leg is FAILED/DISRUPTED/CANCELLED: old → `REPLACED` (`replaced_by_leg_id`), new leg activated (partial unique index on active seq), dependencies rewired.
- **Recovery options are generated lazily** on `GET /recovery/{id}` when the case is `OPEN` (no background timer). Kinds: `REBOOK_LEG` (anchored, same day, still makes the next fixed leg), `SHIFT_DAY` (broken leg next day + downstream legs re-planned; cancels confirmed ones → approval), `CANCEL_ALL` (approval, fees from stored fare rules; `null` fee when unknown, never invented). Road-estimate alternatives are always `RISKY` and never recommended. Re-validation at choose: offer still present and ≤5 % dearer, else 409 `OPTION_STALE` and options regenerate.
- **A second failure** while a case is OPEN/OPTIONS_READY resets it to OPEN (options regenerate with every affected leg); one open case per journey (DB index).
- **Demo scenarios**: `start_scenario` runs a real engine search on the nearest date with cached flight data (`provider_cache.query->>'date'`), picks the option matching the scenario, adds the first OSM hotel with a simulated room, fills placeholder names "Demo traveller N", pre-books listed legs through a `BOOK` Saga and arms faults. If no flight data is warmed it fails with `NOT_READY` rather than inventing prices. `DISRUPT_AFTER_CONFIRM` needs `due_in_minutes` (fired lazily by `process_due`) or the "Disrupt leg now" endpoint.
- **Itinerary/.ics** (pulled forward from P7 because the journey page links it): JSON + RFC 5545 calendar; each event description carries the provenance labels and the demo-booking note; no traveller names.
- Alternatives considered: storing recovery options at failure time (rejected — would need a background task that may not survive sleep); a separate CANCEL Saga per retry inside a recovery (rejected — would bypass the ordering that prevents paying twice).

## D-013 — P5 intelligence: router, agents, RAG, privacy (2026-12-14)
- **No LangGraph checkpointer / interrupts for correctness.** Each planner turn is a fresh graph run over state persisted in our own tables (`search_sessions.requirements`, `chat_messages`); recovery decisions and approvals are durable in `recovery_cases` + `approvals`, which the Saga coordinator checks independently. This satisfies §3.5's "the graph is never the only guard" and rule 6 (nothing relies on an in-process graph surviving Render sleep). `agents/checkpointer.py` keeps an in-memory saver hook for future multi-step graphs. Alternative (AsyncPostgresSaver + interrupt/resume) rejected: extra tables and a second source of truth with no user-visible benefit.
- **Recovery Advisor scope**: the graph only runs `draft_recommendation` (Gemini → Groq → Cloudflare, option facts only); unknown option IDs are dropped, and any failure keeps the deterministic text and order. Option generation, approval and execution stay in `recovery_service`/orchestrator.
- **Chat messages store scrubbed text only** (`security/pii.py`), with `meta.pii_removed` counts. The user sees placeholders such as `[PHONE]` in their own history; the trade-off favours rule 8.
- **Regex/lexicon extractor runs on every turn** and back-fills fields the model missed (it never overrides the model). With every LLM down, typing a trip still fills requirements and starts the search; clarifications/explanations use templates; the policy assistant returns cited passages (`mode=passages_only`).
- **Keyword policy routing short-circuits classification** (refund/cancel/baggage…), saving one LLM call per policy question.
- **LLM kill switch** `LLM_DISABLED=true` (config) forces every fallback (used by tests and for demos without keys).
- **Policy corpus committed**: own summaries of the Railway refund rules (2015) and travel classes, plus MargDarshak's booking FAQ. Airline/hotel/bus policy summaries are not written: doing so without the sources would risk fabricated policy. Listed in USER_ACTION_CHECKLIST.
- **Results explanation**: `explain_results` (LLM over labels/metrics/reason codes only) runs inside the background search task; the deterministic explanation is kept on any failure.

## D-014 — Phase 6 design system (2026-12-14)
- **Skills check (CLAUDE.md frontend rule):** the installed skills were listed at the start of P6; none is a UI/UX, frontend-design, accessibility or design-system skill (the closest, `dataviz`, covers charts, which MargDarshak does not draw). No conflicts to record; `docs/DESIGN.md` (the approved proposal + an implementation map) is the only design authority.
- **Fonts via `next/font/google`** (self-hosted at build, no runtime Google request, no CSP change). Alternative (CSS @import) rejected: render-blocking and a third-party request per visit.
- **Saffron never carries text** (contrast ≈2.4:1); it marks Recommended via border and a bar next to the text label.
- **Rahii is drawn in code** (`Rahii.tsx`, ~4 KB): pose table maps the 12 states onto the 4 core poses with brow/eye/cap variants, exactly as §9 allows until extra poses are drawn. Rahii is aria-hidden; each screen's existing aria-live text announces state.
- **JourneyStrip is aria-hidden**: the same times/durations are in the card's text, so screen readers don't get a second, lossy version.
