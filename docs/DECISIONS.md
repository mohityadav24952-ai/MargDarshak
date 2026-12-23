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

## D-015 — Heritage visual library: `heritage_sites` table (2026-12-14)
- **Schema change beyond the blueprint, requested by the user** (prompts/UI/ui1.txt Part B, plus the 2026-12-14 instruction to import the top 1,500–2,000 monuments into the database). One new reference table, `heritage_sites` (migration 0002). It has RLS enabled with no policies and API roles revoked, as rule 12 requires. It holds no user data.
- **One table with an `images` JSONB array** rather than a separate `heritage_images` table. The background engine always reads a site together with its 1–4 photos, and the photos are never queried on their own. Alternative (a normalized images table) was rejected as an extra join with no consumer.
- **Prominence = Wikidata sitelinks + 100 for UNESCO + 3 if a photo exists.** The ASI list has no popularity signal, so the ranking comes from an objective public one rather than a hand-picked list. The top 2,000 matched sites are kept.
- **Display name = Wikidata label**; the ASI wording is kept in `asi_name`. Category is derived from name keywords (deterministic).
- **`city_id`** = nearest seeded city within 60 km, an FK to `locations`. The loader drops links to cities not yet loaded.
- **Images are URL + attribution records only**; no binaries are stored in Git or the DB. An image is dropped (never guessed) when its author or a free licence is missing.
- **Build-only dependency:** pyarrow is used through `uv run --with pyarrow`, so the app's dependency set is unchanged.
- Alternatives considered: the dataful.in ASI list (needs interactive download; the HF dataset covers the same ASI data with coordinates); Survey of India rows (no names, so not usable as monuments).

## D-016 — Companions, editorial planner UI, route map (2026-12-14)
- **Three companions, one per screen.** The user's directive adds Panda and Meowchu (Explorer Cat) beside Rahii. CLAUDE.md's "one `<Rahii state>` per screen" becomes **one `<Companion state>` per screen**: the user's chosen character, persisted in the store and driven by the same `useRahiiState` states. `components/rahii/Rahii.tsx` was replaced by `components/companion/*`.
- **3D: "3D-ready, models later"** (user's answer). SVG + Motion stays the working art (CLAUDE.md rule). A lazy three.js/GLTFLoader path (`Companion3D.tsx`, `three` dependency) loads only when `public/mascots/manifest.json` names a GLB. No matching licensed models exist (original characters), so none was downloaded; see `docs/MASCOT_ASSETS.md`. Rejected: mixing unrelated free models (inconsistent style and licences).
- **Animations that don't exist are not faked:** walking, jumping and flying have no dedicated cycles; `fly` → celebrating, `sleep` → resting (documented, tested).
- **Planner bar** (From ⇄ To, date, travellers, Plan journey; budget, comfort, more options) replaces the stacked form, with the same request body and validation. The chosen route is the page heading in uppercase ("DEHRADUN → BENGALURU") on home and plan.
- **Agent activity** shows the search run's real per-mode progress (segments, counts, provenance); connection, budget and ranking steps complete only when the run completes. No simulated progress.
- **Route map** is an offline SVG of India from Natural Earth 10m admin-0 (India point of view, public domain), simplified with a stdlib shapefile reader. Stops come from `/locations/{id}`. Lines show stop order (flights curved), not tracks, and the caption says so. Rejected: tile providers (new external service, keys and quota) and MapLibre (bundle weight).
- **Combobox fix:** the picked place stays in the collection; otherwise React Aria cleared the field on blur (found by the new E2E).
- **CSP:** `img-src` adds `https://thumb.wikimedia.org`, the host the Commons API now returns for thumbnails.
- **`/readyz` head** moved to `0002`; a unit test ties `HEAD_REVISION` to the newest migration, and the test DB fixture applies every SQL migration.

## D-017 — Content library and selection (2026-12-14)
- The 350 original lines (`resources/quotes.txt`) become static JSON in `resources/content/`, imported by the frontend through the `@content` path alias (`experimental.externalDir`). There is no backend API and no DB table (per the brief: static content).
- Metadata (category, mood, contexts, themes, animation, priority) is assigned by explicit per-section and per-line maps in `resources/build_content.py`, not at random.
- Selection is a pure function: real-state contexts only; outcome contexts never borrow lines; recency window 12; session seed. **No timer rotation** (user: "restraint hi sabse bada design feature hai"). Details: `docs/CONTENT.md`.

## D-018 — LLM provider defaults and reliability; config check (2026-12-14)
- **Model defaults** checked against official model pages: Gemini `gemini-2.0-flash` is listed "Shut down", so the default is now `gemini-3.6-flash` (listed free). Groq's default is now `openai/gpt-oss-120b`, small `openai/gpt-oss-20b`: production models that appear in Groq's published limits table, where the Llama models do not. Cloudflare and OpenRouter are unchanged. All four remain overridable with `LLM_MODELS_JSON`. A live key test is still the user's step (`verify_llm_providers.py`).
- **Router:** 401/403 is now `LLMAuthError` (provider parked for 1 h, one warning, no key logged); circuit backoff doubles from 60 s to 15 min and honours `Retry-After`; success resets it; a daily budget of 0 disables a provider (reusing `LLM_DAILY_BUDGETS_JSON`, no new variable); `/healthz` reports live states. Same providers, chains and privacy rules.
- **No new providers.** Alibaba Qwen (90-day Singapore trial, then billed), SambaNova (20 requests/day, preview-only models) and xAI (prepaid credits) don't meet "free tiers only"; Qwen is reachable through Groq (preview). See `docs/LLM_PROVIDER_STRATEGY.md`.
- **`scripts/check_config.py`** (+ `pnpm check:config`): offline validation of backend/.env, frontend/.env.local and git-ignore status. It never prints values, never touches the network, and has tests (`tests/unit/test_config_check.py`). It flags the service-role key in the frontend, unencoded passwords, the transaction pooler, IPv6-only direct hosts, and malformed CORS/JSON settings.
- `SUPABASE_SERVICE_ROLE_KEY` and `DUFFEL_TEST_TOKEN` are documented as unused; they are kept in Settings for compatibility.
- **Heritage photos:** Wikidata's curated image (P18) now leads each site's photos and gets a 1.25× weight, after a review showed large category photos (e.g. the Taj Mahal fountain) outranking the iconic view.

## D-019 (2026-12-14): Real 3D companion pipeline; setup guides with exact lines and CMD

- **Request:** replace the SVG mascots with genuine rigged 3D characters, and evaluate Blender + MCP for Blender, Mixamo, Rive and three.js/R3F.
- **Renderer:** keep plain three.js in `Companion3D.tsx`; **no React Three Fiber** (it would duplicate the renderer for one small canvas). Added clip crossfades, one-shot clips that return to the state loop, morph-target blink, Meshopt decoding, a pixel-ratio cap of 1.5 and GPU disposal. The 3D threshold dropped from 120 px to 72 px so the companion next to the planner and page headers can be 3D; the 40 px chat avatar stays SVG, so there is at most one WebGL canvas per screen.
- **CSP:** `script-src` gains `'wasm-unsafe-eval'` (WebAssembly compile only, needed by the Meshopt decoder); JS eval stays blocked. Found by the new browser test.
- **Tests:** `e2e/companion3d.spec.ts` (Chromium) uses the CC0 three.js RobotExpressive model as a fixture only; `pnpm mascot:check` + `tests/mascot-glb.test.mjs` validate GLBs (size, triangles, rig, blink, compression, clip coverage).
- **Blender + MCP for Blender:** reviewed the source of `mcp-for-blender` 2.6.1 (community project; GPL-3.0; unauthenticated localhost socket; arbitrary Python tool; telemetry on by default, opt-out `DISABLE_TELEMETRY`). **Not installed or registered:** this laptop has 5.9 GB RAM, below Blender's 8 GB minimum, and an MCP server without Blender would only add a background process. Exact pinned commands (telemetry off, safe mode on, project scope) are in `docs/MASCOT_TOOLCHAIN_SETUP.md`.
- **Mixamo:** free with an Adobe ID, royalty-free for commercial use, but **humanoid bipeds only**: usable for the Panda and the Meowchu body, not for Rahii's wings or the cat's tail (hand-rigged in Blender).
- **Rive:** not adopted. It duplicates the state machine plus clip mixer, free exports show a splash screen, and it would add a second runtime and canvas.
- **Models:** none exist or were downloaded. Alternatives: commission one artist (recommended), Blender on a ≥ 8 GB machine, or AI generators (not recommended: licences and consistency). The SVG companions stay as the declared fallback.
- **Not run:** `@gltf-transform/cli` (fetched at run time; documented for the user to run). Meshopt decompression of a real compressed file is not yet browser-tested.
- **Setup docs:** `SETUP_API_KEYS.md`, `SETUP_SUPABASE.md`, `SUPABASE_SETUP_CHECKLIST.md` and `USER_ACTION_CHECKLIST.md` now give exact `.env` line numbers, Windows CMD commands and a per-goal table (first launch, DB, Live AI, Live flights, integration tests, production). Fixed: the Ignav check uses `/api/v1/readyz`, not `/healthz`. Migrations and loaders are left for the user to run or approve.

## D-020 (2026-12-14): Windows event loop for psycopg async in scripts and Alembic

- **Found:** on first contact with Supabase, `alembic current` failed on Windows: psycopg's async mode cannot use the default `ProactorEventLoop`.
- **Decision:** `app.db.run_async(coro)` wraps `asyncio.run` and passes `loop_factory=asyncio.SelectorEventLoop` on Windows only. `migrations/env.py` and every `scripts/*.py` entry point use it. Linux (Render, CI) behaviour is unchanged.
- **Alternatives:** a global `WindowsSelectorEventLoopPolicy` (deprecated in Python 3.14); switching to asyncpg (a driver change across the app).
- **Also:** `check_config` flagged an unencoded reserved character in the DB password; the password in the local `.env` was percent-encoded (backup in %TEMP%\margdarshak.env.bak) without printing any value.
- **Migrations:** `exec_driver_sql` passes an empty parameter set, so psycopg parsed `%I` inside `format()` in 0001 as a placeholder and the first `alembic upgrade` failed (rolled back; nothing applied). 0001/0002 now run their SQL through the raw DB-API cursor with no parameters; `tests/conftest.py` does the same with the driver connection.
- **Tests on Windows:** `tests/conftest.py` defines `pytest_asyncio_loop_factories` (Selector loop) on Windows only; the `event_loop_policy` override is deprecated in pytest-asyncio 1.5. A blank `TEST_DATABASE_URL=` now counts as unset (it used to un-skip the DB tests and fail on an empty URL).
- **Local server on Windows:** run `uvicorn app.main:app --reload` (the documented command; the reload subprocess uses the Selector loop). Without `--reload`, add `--loop asyncio:SelectorEventLoop`. Render (Linux) is unaffected.
- **First load into Supabase (2026-12-14):** locations 8,939 (63 cities, 8,697 stations, 116 airports); heritage_sites 2,000 (1,476 with photos); trains 5,197 / train_stops 125,161 (1,612 stops dropped: station not in locations; 11 trains without schedule); transfer_times 992; 4 demo scenarios; policy chunks 17, stored without vectors (Cloudflare not configured; full-text only until `ingest_policies.py --embed-missing`). Seeded codes not found in the sources: stations PRYJ, VGLJ; airport SLV.

## D-021 (2026-12-15): Reasoning-model budgets; Cloudflare and OpenRouter model defaults (F1, F2)

- **Problem:** Groq `openai/gpt-oss-*`, Cloudflare `@cf/openai/gpt-oss-*` and Gemini 3+ reason before answering. The router's answer budgets are small (60–400 tokens), and no provider documents that thinking is excluded from `max_tokens` (Cloudflare's default `max_tokens` is 256). Replies could come back empty and silently fall back.
- **F1:** `ChatProvider` gains `reasoning_models` (model-id prefixes) and `reasoning_body`. For those models `max_tokens` = task budget + `REASONING_HEADROOM_TOKENS` (1,024; a ceiling, not a cost). Groq gets `reasoning_effort: "low"` and `include_reasoning: false` (documented for gpt-oss); Gemini gets `reasoning_effort: "low"` (thinking can't be switched off on Gemini 3/4); Cloudflare documents no effort field, so nothing extra is sent. An empty or whitespace answer now raises `LLMBadOutput`, so the router moves to the next provider. Task answer budgets, daily caps and privacy routing are unchanged.
- **F2:** Cloudflare chat default `@cf/meta/llama-3.1-8b-instruct` → `@cf/openai/gpt-oss-120b` (function calling, 128K context). OpenRouter's default `meta-llama/llama-3.3-70b-instruct:free` was not on OpenRouter's free list (2026-12-14), so OpenRouter has **no default**: a key alone leaves it off (`no_model` in `/healthz` and `/readyz`, a WARN in the config check) until a checked `:free` model is set. `LLM_MODELS_JSON` now overrides per provider instead of replacing all four.
- **Not verified live:** the Cloudflare gpt-oss response shape and Groq's handling of `include_reasoning` are from documentation only; `scripts/verify_llm_providers.py` (user-run, spends free quota) confirms them. If Cloudflare gpt-oss misbehaves, `LLM_MODELS_JSON={"cloudflare":{"default":"@cf/meta/llama-3.3-70b-instruct-fp8-fast"}}` is the documented JSON-mode alternative.
- **Alternatives:** raising every task budget (wastes TPM on non-reasoning models); dropping reasoning models (weaker extraction); picking a new OpenRouter free model unverified (rejected: it may be gone or have no non-logging endpoint).


## D-022 (2026-12-15): Agentic layer: strict schemas, token caps, bounded read-only tools, memory, embeddings
- **Test DB on Supavisor:** the session pooler ignores the startup `options` parameter, so `tests/conftest.py` sets `search_path` to the per-run schema on every new connection (a `connect` event). The suite also blanks every provider key in the environment before settings load, so tests can never use the developer's real keys or spend quota (`tests/unit/test_no_live_providers.py` guards this).
- **Strict structured outputs:** `app/agents/llm/schemas.py` holds strict JSON schemas (all properties required, nullable optionals, `additionalProperties: false`) for classify, extract, RAG answer and recovery draft. Sent as `response_format: json_schema, strict: true` only to models that support it (Groq gpt-oss); if a provider rejects the schema (400) the call retries once in JSON mode without tripping the circuit. Pydantic validation still runs on every reply.
- **Daily token caps** per provider (`LLM_DAILY_TOKEN_BUDGETS_JSON`, defaults groq 150k, cloudflare 100k, gemini 100k, openrouter 50k: all below each free tier's daily limit), counted in `usage_counters` from the provider's reported usage (or characters/4 when none). Checked before every call next to the existing call caps, which are unchanged. The config check warns if a value is raised above the default.
- **Bounded tool loop** (`Router.complete_tools`): at most 3 tool rounds, then a final round with `tool_choice: none`; at most 3 tool calls executed per round, results capped at 4,000 characters, each round counted against call and token caps; not cached. Only for task `answer_about_results` (user text: Groq → Cloudflare → OpenRouter, never Gemini).
- **Read-only tools** (`app/agents/tools.py`): `get_search_results`, `get_option_detail`, `search_policies` (query PII-scrubbed), `lookup_location`. They read only the current planner session's latest completed run and carry provenance labels; there is no tool that writes, books or cancels.
- **Grounding guard:** a tool-loop answer is shown only if every ₹ amount, HH:MM time and option number in it appears in what the tools returned in that turn; otherwise a deterministic answer built from the stored options is shown (also the answer when no LLM is available).
- **Conversation memory:** the last 6 stored messages (already scrubbed; 400 characters each) go with user-text tasks (classify, extract, results Q&A). Gemini-eligible tasks get no history. `trim_messages` drops the oldest history first.
- **Cloudflare tool calling disabled** (`supports_tools=False`): in the live check the OpenAI-compatible endpoint returned 400 on a tool round-trip and, on retry, answered without calling the tool. Chat and JSON prompts on Cloudflare gpt-oss work. Tool tasks therefore use Groq, then the deterministic answer.
- **Gemini key format:** newer AI Studio keys don't start with `AIza`; the config check accepts 39+ characters of `[A-Za-z0-9._-]`.
- **Live verification (2026-12-15, `verify_llm_providers.py --features`, synthetic prompts only):** Groq gpt-oss-120b plain + JSON ok; Groq gpt-oss-20b strict schema ok; Groq tool round-trip ok; Cloudflare gpt-oss-120b plain + JSON ok; Cloudflare bge-base embeddings 768-d ok; Gemini 3.6 Flash JSON ok, plain-text call timed out once (8 s task timeout; it is a fallback only for system-fact tasks). OpenRouter skipped (disabled by choice).
- **Embeddings:** `ingest_policies.py --embed-missing` filled all 17 chunks on the main DB; a re-run embedded 0 (idempotent by content hash). A refund question retrieved with `used_vectors: true`.
- **Alternatives:** LangChain tool agents (heavier, hides the loop bounds); letting the LLM answer without grounding (rejected: rule 1); sending history to every task (rejected: Gemini privacy rule).
- **Bugs found by the first DB-backed run (2026-12-15), fixed:**
  - `run_idempotent` read `session.id` after `db.rollback()` had expired the session row; async SQLAlchemy cannot lazy-load there, so **every business error (400/404/409) inside an idempotent POST became a 500** and its error response was never stored for replay. The id is now read once before the handler runs.
  - A failed BOOK step committed the leg's FAILED status, then opened the recovery case in a second session and transaction. A read in between derived the journey as PLANNED. The case now opens in the step's own transaction (`due.on_leg_failed(db, journey, leg_id)`), as in the §7 Scenario A sequence.
  - With an open case the journey derives **RECOVERING** (the §6.2 status list and `test_state_machine.py`); the API test had expected AT_RISK, which §7 shows only before the case exists. The test now asserts RECOVERING. **Decided by the user (2026-12-15): RECOVERING is the canonical journey status while a recovery case is open**; AT_RISK is not given precedence in this phase (no domain-rule change).
  - `runner.run()` waits for steps due within KEEPALIVE; under a test's frozen clock a future step never becomes due, so the loop never ended (the hung run). `run(wait_for_future=False)` returns when nothing is due now; tests use it, production keeps the default. The timeout-reconcile test now advances its frozen clock while it waits instead of once up front (the order of the clock jump and the book step was a race).
  - Stale test expectations: 31 tables (heritage_sites came with migration 0002); the P5 chat contract asks for the traveller count (passengers has been required since P2) before a search starts.
- **Test-run notes:** the free Supabase pooler and this connection are slow (about 1 minute per booking test) and the network dropped twice during runs (DNS failures). DB tests are run one process at a time to stay inside the session pooler's connection limit.
- **Policy answers applied the wrong time band (found in the live check, fixed):** asked about cancelling a 3AC ticket "10 ghante pehle", the generated answer quoted the flat charge for "more than 48 hours"; the existing guard passed it because ₹180 is in a retrieved passage. Fixes, all deterministic: (1) `guard.question_hours` reads the time the question states (hours, ghante, days, din) and `guard.band` reads the band from a passage heading; a generated answer is rejected if none of its banded citations contains that time, or if the band it names first excludes it, and the passages are shown instead; (2) passages whose band contains the time are placed first in the prompt and in the passages-only fallback; (3) retrieval promotes the best-ranked band-matching candidate (of up to 16 fused candidates) into the top 5 when fusion missed it, which was the case for the Hinglish question; (4) the prompt asks the model to match conditions and name the band first. Live re-check: 10 hours → 50% band (generated), 30 hours → 25% band, 3 days → flat charge, 2 hours → passages-only with the "less than 4 hours" rule first (the model chose a wrong band again and the guard rejected it).
- **Call-budget override replaced the whole map (fixed):** `LLM_DAILY_BUDGETS_JSON={"groq":0}`, the documented way to switch off one provider, left every unlisted provider at 0 calls (all AI silently off) while `/readyz` still said "ready". It now merges per provider over `DEV_LLM_DAILY_CAP` like the model and token overrides. Found by the live fallback check; verified live afterwards: with Groq at 0, classify, extract and the policy answer ran on Cloudflare gpt-oss.
- **Lost update on the derived journey status (fixed):** `test_sold_out_opens_recovery_and_rebooks` passed alone but failed once in the full suite with BOOKING_IN_PROGRESS. Cause: `GET /journeys/{id}` runs `process_due` → `refresh_status`, which read the legs while the booking step was still PROCESSING; the step then committed FAILED + case + RECOVERING, and the GET's commit wrote its stale status over it. Users polling a journey during a booking could see this too (until the next read). `refresh_status` now takes `SELECT … FOR UPDATE` on the journey row (reloading it) before reading legs, so derivations are serialised and each reads committed state; lock order stays legs → journey, and step transactions hold it briefly (the supplier call is in a separate session). `test_status_derivation_is_serialised_on_the_journey_row` fails without the lock and passes with it.
- **Final verification (2026-12-15):** unit 290 passed; DB-backed suite on the Supabase test project 32 passed, 0 failed, 0 skipped (28 original + 4 new); ruff check and format clean; OpenAPI unchanged. Live (main DB, Demo Mode, synthetic text): Groq gpt-oss-120b/20b chat, JSON, strict schema and a tool round-trip; Cloudflare gpt-oss-120b chat and JSON, bge-base embeddings; Gemini 3.6 Flash JSON; planner conversation with memory → search → results question answered through the tool loop and accepted by the grounding check; policy answers checked in four time bands; with Groq's call budget at 0, chat tasks ran on Cloudflare and results questions used the deterministic answer.
- **Known limitations:** Cloudflare tool calling is disabled (live failure), so results questions use Groq or the deterministic answer; Gemini's plain-text verification call timed out once at the 8 s task timeout (its JSON call succeeded; it is only a fallback for tasks without user text); a refund question for "2 hours before departure" gets the passages-only reply (the correct rule first) because the model chose a wrong band and the guard rejected it; one results question may use up to 4 Groq calls against the free-tier daily request limit; the DB suite takes about 10 minutes on the free session pooler.


## D-023 (2026-12-15): Cinematic "Night Route" redesign; Rahii 3D is a mandatory, tracked deliverable
- **Direction:** the user approved the cinematic direction in `prompts/UI2/` (master brief + reference images) on 2026-12-15. It supersedes the Milestone light palette of DESIGN.md §3; layout principles, provenance rules, the single ProvenanceBadge renderer, Demo banner, ticket language and accessibility rules stay. DESIGN.md gets a "Night Route" section that overrides §3–§5.
- **Tokens** (`frontend/styles/tokens.css`): one dark theme. Night navy surfaces in four levels (page, panel, inset, control) plus `--panel-scene` (a mostly solid panel over a scene; no frosted glass), warm ivory ink, antique gold for actions, route and brand, saffron only for selected places, green only for success, coral only for errors, lilac + hatch only for Simulation. `--marg-teal` aliases gold so every pre-D-023 component follows. Measured contrast in the token file header (all text ≥ 4.5:1). Type unchanged (Fraunces, IBM Plex Sans, Plex Mono for IDs only) with a new scale; radius follows hierarchy (8/14/22).
- **Quality tiers** (`frontend/lib/visual.ts`, footer `VisualSetting`): STATIC (no animation), 2D (SVG scenery + Motion), 3D (lazy WebGL on capable devices: WebGL2, fine pointer, wide screen, ≥ 4 GB device memory, no save-data, no reduced motion). Chosen once per session; the user's choice overrides, but 3D is never forced without WebGL; a failed 3D load drops to 2D for the session.
- **Home hero:** India in relief, built from Natural Earth 1:50m shaded relief (public domain, cropped and graded by `scripts/crop-india-relief.py`, 172 KB WebP) draped on the existing Natural Earth outline; the 3D tier extrudes the same outline (no reshaped geography), renders on demand only and keeps DOM labels. Only the places the traveller picked are marked, at `/locations` coordinates; no route, vehicle or price appears before a search. Clouds are original procedural art (`scripts/make-clouds.py`).
- **Rahii (user instruction, 2026-12-15):** the 3D character matching `prompts/UI2` (blue explorer bird, cream belly, large warm eyes, tan hat with compass badge, saffron scarf, leather pack with bedroll) is a **mandatory deliverable**, not an optional enhancement. `RahiiFigure.tsx` (shaded SVG) is the low-tier fallback and the placeholder until the model exists; it is not the final mascot. 3D animation is not reported complete until a real model with working clips is integrated and passes `pnpm mascot:check` and `e2e/companion3d.spec.ts`.
- **Rahii candidates evaluated (2026-12-15):** the six GLBs in `public/mascots/candidates/` (Quaternius bird, pigeon, cat ×2, panda; jtoastie cat) are generic low-poly animals, not Rahii: wrong silhouette, no accessories, flat materials. Rejected for Rahii (user rule: no unrelated generic bird). Free marketplace birds (OpenGameArt CC0 pigeon/bird, Sketchfab CC-BY) are realistic or low-poly species, also unrelated. No existing asset matches; Rahii must be produced from the character sheet (image-to-3D + rig, or an artist). Choice of production route is the user's (paid services need approval); see PROGRESS "Rahii track".
- **Alternatives:** keep Milestone light (rejected by the user); full-page WebGL (rejected: one canvas per screen, low-end devices); a generic CC0 bird (rejected by the user).
- **Rahii production route (user, 2026-12-15): free tier only.** No paid plan or commission. Free routes, in order: (1) Meshy free plan image-to-3D from the character sheet (output CC BY 4.0: commercial use allowed with credit to Meshy in the About page and `docs/MASCOT_ASSETS.md`; download limits on the free plan to be checked in the account), with Meshy's free auto-rig + animation clips; (2) if Meshy's free download is untextured or too coarse, an open-licence image-to-3D model run on a free hosted demo (licence checked before use; outputs must allow commercial use), rigged with Meshy's or Mixamo's free auto-rigger (wings rigged as arms, so wave and point work). Known ceiling of the free route: feathers are painted texture, not strands; blink and facial expressions need shape keys that the auto-riggers do not add (Blender is not installed on this laptop), so the face may stay static in 3D at first. These limits are reported, not hidden; the SVG stays the fallback.
- **Stage 3–4 notes (2026-12-15):** search activity shows only what the run reports. The old per-step list ("Evaluating connections", "Budget analysis", "Ranking routes") implied steps the backend never emits; it is now one "Combining legs and ranking journeys" step, active only when no segment is still running, with the engine's own counters (`candidates`, and rejections `buffer`, `wait`, `window`, `budget`, `deadline`) as its summary. Transport modes get their own tokens (`--mode-train/-flight/-bus`). `RiskChip` shows an unknown risk value neutrally instead of as danger (the showcase fixture had sent `"low"`; fixed to `SAFE`).
- **One canvas per screen on home (bug in stage 2, fixed):** with a companion GLB listed, the 3D hero map and the 3D companion made two WebGL canvases. The companion has priority; the hero map stays SVG while a 3D companion is planned on the screen (`useCompanion3dPlanned`). Composing Rahii into the hero scene's single canvas is part of Rahii R5. The STATIC ("Still") tier now also keeps the companion as SVG.
- **Verification builds** use `NEXT_DIST_DIR=.next-verify` (`next.config.ts` `distDir`), so a production build never overwrites the `.next` folder of a running `pnpm dev` (that happened once on 2026-12-15 and broke the dev server until restart).
- **Stage 5 + home fixes (2026-12-15):** the option page's primary action says what happens next ("Continue to booking" / "Continue to demo booking") instead of "Book this route", because Live legs are booked on supplier sites. Home hero bugs from stage 2, fixed: the CC BY-SA photo credit was hidden (under the planner on desktop, `display: none` on mobile) and could not be clicked (the hero stage and the 3D canvas covered it); it is now visible at every width, the hero stage passes clicks through outside its content and the decorative map takes no pointer events. The hero map is limited to the band between the headline and the planner, so a marked destination is never under the planner. Showcase fixtures now match the API (`TransferOut`, per-facet leg provenance).
- **Stages 6–11 (2026-12-15):**
  - Booking workspace is three numbered steps (travellers, bookings, history) because they are a real sequence; legs replaced by recovery move into a closed disclosure. Booking cards keep the ticket shape (DESIGN §6: booking cards only).
  - Trip progress is computed from scheduled times and recorded booking events, labelled "Not live vehicle tracking." No vehicle position or delay is shown because no source provides one (rule 1).
  - Leg details show only attributes the source returned, each with its own provenance badge, and list the fields it did not provide; `JourneyLegOut` has no attributes, so details appear on the option page only.
  - Recovery: "Recommended" appears only when the backend marks the option; null fees read "Set by the supplier", never ₹0.
  - Approval dialog: the countdown is no longer an aria-live region (it announced every second); screen readers get the expiry time once.
  - Demo centre: deleting demo journeys now needs a second, explicit confirm (it was one click).
  - Primary buttons lose their gold glow shadow (brief: no decorative glows). Below 640 px the main nav wraps to two rows; before, "About" and "Policy help" were off-screen with no scroll cue.
- **Rahii production attempts (2026-12-15), outcome: on hold by the user.** Meshy free: generation, remesh, auto-rig and three clips work, but every export needs a paid plan, so the free route ends at download. The model stays in the user's Meshy account. Hugging Face Hunyuan3D-2.1: the textured pipeline exceeds the free ZeroGPU duration; Hunyuan3D-2: shape only. Tripo free: exports allowed but non-commercial and public; no free rig. Mint Modeler: paid generation. Tencent Hunyuan 3D studio: needs the user's own login; not tried. No paid plan was bought (user rule: free only). The SVG remains the fallback and is not the final mascot.

## D-024 (2026-12-15): Rahii is one SVG + CSS character driven by a pure engine; supersedes parts of D-016 and D-023
- **User decisions (2026-12-15), after the Placey audit and the Rahii proposal:**
  1. **Rahii is the only final mascot.** Panda, explorer cat, the companion picker and the 3D mascot path are retired,
     but only after the new Rahii has replaced every current mascot use, all relevant tests pass and the user has
     approved the removal. Nothing is deleted before that. Three.js stays for the map.
  2. **Placement:** one contextual Rahii slot inside each screen (no fixed corner mascot); size and placement adapt to
     screen and context. The compact chat version and the larger WakeGate/home presentation stay.
  3. **Docs:** DESIGN.md §9 is updated and D-016/D-023 are superseded here, keeping the history below them intact.
- **Supersedes in D-016:** the three selectable companions (Rahii, panda, explorer cat) and the picker. The D-017
  content library and selector stay; panda and cat lines stay in the repository until the approved removal.
- **Supersedes in D-023:** "Rahii 3D is a mandatory deliverable" and "the SVG is only the fallback". Rahii is now a
  modular SVG + CSS character for the current implementation (no 3D mascot; no Blender, paid generation or local
  models; ₹0). The rest of D-023 (Night Route tokens, tiers, screens, one canvas per screen) is unchanged. The 3D
  attempts recorded in D-023 remain as history.
- **Architecture (from the Placey audit; reuse / improve / new):** mood, reaction, expression, motion and speech are
  separate channels. Pure engine in `frontend/components/rahii/engine/` (no React, no DOM, no clock reads):
  `events.ts` (typed product events, real state only), `planner.ts` (event → intent: priority 0 critical … 5
  ambient, scope, dedupe key/window, cooldown, speech context, cancels), `arbiter.ts` (one reducer: duplicate →
  cooldown → hidden tab → typing → cancels → play / preempt / queue with TTL, max 2; `route`, `visibility`, `typing`,
  `reset`; `nextDeadline` so a host needs one timer), `context.ts` (mood from stored statuses), `machine.ts`
  (presentation), `speech.ts` (`canSpeak`, reading time, only priorities 0–1 announced; lines from the unchanged D-017
  selector), `ambient.ts` + `rng.ts` (seeded). Placey patterns reused: pure rule modules, reading-time formula,
  speech kinds with a hold, emit after success. Improved: priority arbitration and queue (Placey has one reaction
  slot and a FIFO motion queue), dedupe, scoped route changes, seeded randomness, tests (Placey has none).
- **Step 1 implementation detail:** engine files import each other with explicit `.ts` paths so `node --test` runs
  them with built-in type stripping; `frontend/tsconfig.json` gains `allowImportingTsExtensions` (valid with
  `noEmit`; Next resolves these imports). Alternative considered: a bundler or `tsx` for tests (new dependency, rejected).
- **Steps 2–6 implementation (2026-12-15):**
  - Character: `components/rahii/character/RahiiSvg.tsx` (one memoised SVG; parts named `rh-*`; per-eye clip
    paths via `useId`) and `expressions.ts` (11 expressions as data → CSS custom properties). The old
    `RahiiFigure`/`poses.ts` artwork is untouched and no longer rendered.
  - Motion: `app/rahii.css` (blink, breathing, head bob, scarf sway; one-shot wave, greet, farewell, point, wing
    raise, flutter, think, hop, happy bounce, celebrate, nod, land). Transform/opacity only; paused when the tab is
    hidden or Rahii is off screen (IntersectionObserver); stopped by `prefers-reduced-motion`, the STATIC tier and
    the user's "Movement" setting.
  - Runtime: `store.ts` (pure factory: injected clock, RNG and storage), `runtime.tsx` (singleton, one timer aimed at
    the next deadline, route/visibility/typing listeners), `bridges.ts` (emit only on observed transitions of stored
    statuses), `Rahii.tsx` (slot: primary or compact), `RahiiSettings.tsx` (footer: Show / Speech / Movement, key
    `rahii:v1`). No new dependency; no provider component was needed because the store is an external store read with
    `useSyncExternalStore` (simpler than Placey's provider; same effect).
  - Lines: `resources/content/mascot_dialogues/rahii_events.json`, 25 original lines (RE001–RE025). The 50 verbatim
    lines in `rahii.json` are unchanged (its source test still checks them). Every speaking event has at least one
    line (unit test).
  - Screens: home (180, planner bridge; the companion picker is no longer rendered), plan (72, search bridge, sort
    event), journey (72, journey bridge; context from stored journey/leg status), recovery (72, recovery bridge), chat
    (40, compact), WakeGate (120; greets only after a real cold start of more than 3 s).
  - Lab: `/rahii-preview` (character, motion, behaviour with a fake clock, speech). Returns 404 in production unless
    `NEXT_PUBLIC_RAHII_LAB=1` is set at build time; `noindex`.
  - Not yet removed (awaiting the user's approval, decision 1): `components/companion/*` (Companion, CompanionArt,
    Companion3D, CompanionPicker), `components/content/MascotDialogue.tsx`, `components/rahii/{RahiiFigure,poses,
    useRahiiState}`, panda/cat lines, `public/mascots/manifest.json`; `e2e/companion3d.spec.ts` is skipped with a reason.

## D-025 — Performance pass without feature loss (2026-12-16)
Measured first (production build on :3000, warm local backend, fresh browser profile, median of 5): home LCP 1.78 s,
hero visible 1.6 s, although the HTML was ready at 0.4 s. Cause: WakeGate replaced the whole page until /healthz and
POST /sessions had answered, so the server HTML held only the wake card and the hero image was found late.
- **Page renders at once; requests wait instead.** `lib/api/ready.ts` holds every API request in the client
  middleware until the backend is awake and a session exists (`POST /sessions` waits only for the backend). Screens
  show their own loading states meanwhile; nothing is faked. WakeGate always renders its children; the wake card
  (companion, timer, Retry) is a fixed panel shown only if the API is still not ready after 1.2 s, so a warm start
  never flashes it and nothing shifts. After: LCP 0.57 s, hero visible 0.9 s (same method).
- **Hero image preloaded** (`preload()` of the relief texture on the home page) and **API preconnect** in the layout.
- **Session creation has a 10 s timeout.** A request that never answered left every page waiting forever (seen in
  e2e at cold start); abort marks the backend asleep, WakeGate pings and retries the session.
- **Journey events are incremental.** `useJourneyEvents` asks only for events after `next_after` and appends them
  (deduplicated by id; pages through the backend's 200-event limit, which previously hid newer events on long
  journeys). Polls every 4 s while booking work runs, 15 s otherwise, and stops for COMPLETED/CANCELLED journeys with
  no active Saga or open recovery case; any journey `version` change or mutation still fetches new events at once.
- **Backend round trips:** idle-ping instead of `pool_pre_ping` (`db.py`, tests in `test_idle_ping.py`), notifications
  in one query, location search joins the city name. Measured locally: notifications 413→250 ms,
  locations/search 390→227 ms, sessions/me 254→166 ms.
- **Supabase SDK loaded on demand** (`lib/supabase.ts`): home first-load JS 389→325 kB.
- Kept as is: the lazily loaded three.js map (loads after the page is visible), every animation and image.
- Not done: Redis or a queue (the delay is network round trips and Render sleep, not database work); deploying Render
  in Singapore next to Supabase is the largest remaining gain and happens at deployment.

## D-026 (2026-12-16): Work-in-progress panel; Render in Singapore; per-request timing
User feedback: the app felt slow and silent while planning or booking. Decisions:
- **Work-in-progress panel** (`components/shell/BusyNotice.tsx`, `lib/busy.ts`). Screens register real work with
  `useBusyNotice`: starting a search (from the click until the plan page opens), a queued or running search (detail
  = the run's own segment counts, clock from `started_at`), a booking Saga or PROCESSING leg, a return-trip setup, a
  recovery case that is OPEN or EXECUTING. One panel, highest priority first (booking > recovery > return > starting
  > planning); appears after 500 ms so quick actions never flash it; the traveller can hide it; carries the Demo tag
  for demo work. It never shows a percentage or time estimate it does not have. Hidden while the backend is waking
  (the wake notice already explains that wait, and now says started work continues on its own). One always-mounted
  `role="status"` region announces phase changes, not the ticking clock. Bottom-right, same surface as the wake
  notice (DESIGN.md Night Route tokens); the route glyph's marker stops under reduced motion and the STATIC tier.
  Alternatives: a modal (blocks the page for work that does not need it); per-screen banners only (easy to miss).
- **Polling gaps fixed:** a `queued` search run (MAX_CONCURRENT_SEARCHES reached) and an `OPEN` recovery case were
  not polled, so the page could wait forever.
- **Render region = Singapore** (`render.yaml`), next to the Supabase project (ap-southeast-1). Measured from the
  laptop in India with the new timing: one simple query costs 170–400 ms of database time and the app's own work
  ~5 ms, so the latency is network distance; the same query from Singapore is a few ms. Render cannot move a
  service, so an existing one must be recreated. Supabase stays where it is (Render has no India region; a Mumbai
  database would add ~60 ms per query from a Singapore backend).
- **Per-request timing:** a SQLAlchemy cursor-event timer (`app/db.py`, contextvar per request) feeds a
  `Server-Timing: app;dur=…, db;dur=…;desc="N queries"` header (with `Timing-Allow-Origin` for allowed origins only)
  and `db_ms` / `db_queries` in the request log. No SQL text or parameters are recorded.
- **Keep-warm (operator action, no code):** an external pinger hitting `/api/v1/healthz` every 10 minutes avoids the
  free plan's 30–60 s cold start. Speed only; nothing depends on it for correctness (rule 6).

## D-027 (2026-12-16): Live tracking (OpenSky flights, opt-in phone location) and calendar for confirmed tickets
User brief: real tracking instead of schedule-only progress, and Google Calendar for confirmed tickets, with no
fake LIVE data, no OAuth or paid service, and no traveller location on the server. Provider approval: the user
named OpenSky Network in the brief.
- **Flights: OpenSky Network** (`app/providers/flights/opensky.py`, `app/services/tracking_service.py`,
  `GET /journeys/{id}/legs/{leg_id}/flight-position`). `/states/all` with the route's bounding box (airports ±1°),
  anonymous by default (400 credits/day; ≤25 sq° costs 1 credit); optional OAuth2 client credentials
  (`OPENSKY_CLIENT_ID/SECRET`, 4,000 credits/day). Strict match: the flight number's airline must be in a verified
  IATA→ICAO callsign table, the callsign must match exactly, exactly one aircraft may carry it, and its last
  contact must be ≤120 s old; otherwise `not_matched` with the reason and no position. Connecting flights are
  `unsupported`. Called only from 45 min before departure to 45 min after arrival, at most once per box per 30 s
  (in-process cache, speed only) and within `OPENSKY_DAILY_CAP` (150, usage_counters). LIVE badge with source
  "OpenSky", last report time and attribution. Only the bounding box is sent to OpenSky.
  Unverified: OpenSky's terms-of-use page returned 403 to our fetch, so its conditions for this kind of use and
  any attribution wording must be read by the user before production use. Alternatives: AviationStack (100
  calls/month, status not position), AeroDataBox (paid tiers) — not chosen.
- **Trains and buses: the traveller's own phone, opt-in** (`components/booking/usePhoneLocation.ts`,
  `LiveTracking.tsx`, `lib/tracking.ts`). Browser Geolocation `watchPosition` starts only on "Share my location";
  stops on "Stop sharing", when the journey page unmounts, or when permission is revoked (Permissions API
  `onchange`); denied/unsupported/unavailable/timeout and stale (>2 min) fixes are explained. The position lives in
  component state only: never stored, sent, logged or given to Rahii; an e2e test asserts no request carries it.
  Labelled "Your phone's location … not where the train is". No route geometry exists, so distances are
  straight-line and say so. Estimates (ESTIMATED badge) assume the leg keeps its own scheduled average pace from
  where the phone is; connection risk compares that estimate with the next leg's departure and the stored
  `min_buffer_min` (ok ≥15 min slack, tight 0–15, at risk <0); before departure, distance to the departure stop
  at an assumed 20 km/h. Off-route (outside an ellipse around the two stops), coarse (>3 km) or stale fixes give
  no estimate. Risk alerts link the open recovery case if there is one and the next booking's site; nothing
  changes booking state.
- **Calendar** (`app/services/calendar_service.py`, `GET /journeys/{id}/calendar`, `GET /journeys/{id}/calendar.ics`,
  `components/booking/CalendarPanel.tsx`, replacing the old "Add to calendar (.ics)" button; the itinerary
  endpoint is unchanged). An event only when the leg and its active booking are CONFIRMED by SUPPLIER, SANDBOX,
  USER_REPORTED (handoff reported booked, with the reference), or SIMULATED in a Demo journey (titles say
  "[Demo]", descriptions "No ticket was issued"). Handoffs not reported back, pending, failed, disrupted or
  cancelling legs are listed with the reason. Google Calendar "TEMPLATE" links (UTC instants, `ctz=Asia/Kolkata`)
  per leg and one whole-journey event (first departure → last arrival, legs in the description); the traveller
  reviews and saves (no OAuth). The .ics carries up to 3 chosen reminders (VALARM), UID = leg id and SEQUENCE =
  leg version, so re-import updates instead of duplicating; Google links cannot de-duplicate, so the device
  remembers which links were opened (localStorage, ids and dates only). Overnight legs end on the next day.
  The booking reference goes into the event (it is the traveller's own ticket data; rule 8 covers names, phones,
  emails and ID numbers, none of which are included).
- Folder structure: new files sit in the existing `providers/flights`, `services`, `components/booking` and `lib`
  folders; routes are added to `api/routes/journeys.py`. No new dependency.

## D-028 (2026-12-16): Footer "Visuals" control removed
The user found that the Automatic / Cinematic 3D / Standard / Still selector made no visible difference and asked
for it to go. The tier logic (D-023, `lib/visual.ts`) stays and always runs on "auto": the device decides, the OS
reduced-motion and save-data settings still turn motion off, and Rahii keeps its own settings. A previously stored
choice is dropped on load (store `merge`). Deviation from DESIGN.md "Tiers" (user-requested).

## D-029 (2026-12-16): exact-ticket handoff card; search finishes before the LLM explanation
- **Handoff card** (`app/services/handoff_service.py`, `JourneyLegOut.handoff`, `HandoffLinksOut.details`): built
  only from the stored offer snapshot. Train: number, name, station codes, date, IST times, classes and the
  fare with its provenance word, plus IRCTC search and NTES links. IRCTC publishes no deep-link format, so
  the card tells the traveller what to enter; availability stays "only on IRCTC". Bus: route pages on redBus
  (`redbus.com/bus-ticket/{a}-to-{b}`), Cleartrip and EaseMyTrip first, with the redBus/AbhiBus home pages as
  fallbacks. The patterns come from public web-search results on 2026-12-16; the pages were **not fetched**
  (redBus timed out, AbhiBus refused automated fetches), and a city slug can differ on a site. Flight: the
  stored exact fare link (Ignav) or a Google Flights query. Hotel: the property's site or a map search.
  Opening a link never changes booking state; "I booked it" with a reference is still required (rule 5/never).
- **Search latency:** the run is completed with the deterministic template explanation; the optional LLM
  wording runs afterwards (`enrich_explanation`) and replaces only `stats.explanation`
  (`explanation_pending` flag; the results page polls every 2 s for at most 30 s). A restart loses only the
  wording. `stats.timing_ms` records `search` and `explain`; the log line `search_run_done` adds `persist_ms`.
  Progress writes were already batched by the 2 s heartbeat, so no change there (not measured as a problem).
- Alternatives rejected: scraping or private provider APIs (rule 9); a paid bus API.

## D-030 (2026-12-17): end-to-end bug report fixes (booking errors, references, connections, names, demo preview)
Found on journey fc397d8c (Demo Mode, Bengaluru → Delhi train → Shimla bus, both legs supplier handoffs) and its
results page. Causes were confirmed from the database before changing code.
- **"Already in progress." was not a stuck lock.** The journey never had a Saga. Every early click was rejected
  with `LEG_NOT_BOOKABLE` (`TRAVELLERS_REQUIRED`, or "this leg is already with the supplier"), and
  `friendlyError` mapped *every* `LEG_NOT_BOOKABLE` and `SAGA_ACTIVE` to "Already in progress". The old error
  also stayed on screen after the travellers were saved. Fix: each code gets its own message (travellers needed,
  leg state, another step running, validation); the workspace shows only the latest action's error; booking
  buttons are disabled with a hint until travellers are saved and ignore repeat clicks while pending.
- **Handoff legs** never take the Saga slot, so `leg_actions` no longer hides their "book" action while a Saga
  runs on another leg, and the UI no longer disables them for it. "Book on supplier site" is now a real link:
  the supplier page opens on the click (no server round trip, no pop-up blocker), and the click is recorded as
  before (BOOK_REQUESTED + HANDOFF_STARTED), which shows the reference form on the card.
- **Stale idempotency reservations:** a reservation with no stored response older than 60 s (its request died
  with the process: restart, deploy, sleep) is released, and the same key runs again instead of answering
  "still in progress" for ever (rule 6). The existing paths already completed or deleted the reservation on
  success, business error and unexpected error. Kept the one-active-Saga rule in Demo Mode: the report asked to
  "bypass locks in Demo Mode", but rule 7 applies to every journey and the lock was not the cause.
- **Booking reference:** the user-reported reference must look like one (3–64 letters, digits, space, `/`, `_`,
  `-`, starting with a letter or digit, with at least one digit). "done" was stored as a confirmation. The button
  is now "Mark as booked" next to "Booking reference (PNR or booking ID)", with the same check in the browser.
  Rejected: generating a mock PNR for handoff legs. Those are real supplier handoffs even in Demo Mode, and an
  invented reference would be fabricated confirmation data (rule 1). Simulated legs already get the simulator's
  reference with the Simulation label. Existing rows with "done" are left unchanged.
- **"Risky connection, 0 min spare" on every route:** a trailing flexible road leg (bus estimate with no
  timetable) was scheduled at exactly *arrival + required buffer*, so the margin was 0 by construction, and
  D-002 then made it RISKY (estimated transfer). It is now planned with a SAFE 60 min margin after the required
  buffer (the same target as the backwards case, D-009). The margin shrinks, never below the buffer, when a hard
  arrive-by deadline needs it. The same rule applies when a flexible leg is swapped in after a fixed leg.
  "Spare" still means minutes beyond the required buffer (transfer + change-over). On the reported journey,
  70 min = 40 min estimated transfer + 30 min buffer.
- **City ids in titles:** journey titles are created from city names, and stored titles with `city:…` ids are
  shown with names (journey, list, itinerary, calendar, .ics) using the cached reference data (no extra query
  while warm).
- **Destination photo:** the "nearby" tier (≤ 200 km) was captioned "A glimpse of your destination". Now only the
  city tier says that; nearby says "Near {destination}, about N km away", and a destination-tier site, when
  drawn, is always first (the page shows the first item).
- **Results summary:** the LLM summary came back as Markdown (bold, bullets, its own numbering such as "1." and
  "3.") in a plain-text paragraph, and got prices rounded down (₹1326 next to a ₹1,327 card). The facts now carry
  the rank, duration text and the exact price text of the card (half-up rounding, `domain.money.whole_rupees`,
  also used by the results Q&A tool and handoff card), the prompt asks for plain sentences, and any Markdown list
  markers or emphasis are stripped before the summary is stored.
- **Demo trip preview** (`components/booking/DemoTripPreview.tsx`, pure logic in `lib/demoTrip.ts`): Demo Mode
  only, client-only. A simulated clock (play/pause, keyboard-accessible slider, on time / 20 / 60 min late) moves
  each leg from upcoming to in progress to completed, draws a simulated vehicle on the route map (dashed lilac
  ring with the text "Simulated", so not colour alone), and shows the effect of the delay on the next connection.
  Nothing is sent or stored, and no booking or leg state changes. Every value carries the Simulation badge.
  Rejected: server-side fast-forwarding of the clock or leg states. That would change real state and break the
  deterministic core.
- **Slowness:** no polling loop or duplicate effect was found. The journey polls every 15 s (1.5 s only while a
  Saga runs) and events are incremental (D-025). The cost is database round trips from the laptop to the
  Singapore pooler (170–400 ms each, D-026), about 8–10 per journey read, and the misleading error made it feel
  stuck. The project uses Postgres (Supabase), not SQLite. Not changed further.

## D-031 (2026-12-17): flights explained, no double booking clicks, "Device location", location refresh, arrival dialog
- **Flights missing:** not a filter or ranking bug. Flight segments are searched (airports with IATA codes: 116/116;
  `eligible_modes` only needs both cities to have an airport and ≥ 150 km), and ranking gives flights a high
  comfort score. Every flight lookup returned `no live flight source configured and no cached prices`:
  `IGNAV_API_KEY` and `SERPAPI_API_KEY` are unset and `provider_cache` holds no flight entries. Demo Mode has no
  simulated flights by design (§5.3 simulates buses and rooms only). Fix in code: the results page now says so
  (`MissingModeNotice`), outside the collapsed activity panel. Flights appear once a key is set (or the cache is
  warmed with `scripts/warm_flight_cache.py`). Adding a simulated flight adapter for Demo Mode would be a provider
  change: left to the user. Shimla has no airport row (SLV), which affects only Shimla itself.
- **Book on a confirmed leg:** the server never offers "book" for a confirmed leg. The stale card kept its button
  between the 202 and the refetch, and a second click reached a leg the simulator had already confirmed. The book
  and book-all mutations now update the cached journey at once (handoff → HANDOFF_REQUIRED with its form, other
  modes → PROCESSING with no actions); the refetch restores the server truth either way. The handoff confirm buttons
  are disabled while a confirm is pending. If it still happens (two tabs), the message says "This leg is already booked."
- **Copy:** "Your phone's location" → "Device location", "where your phone is" → "where your device is", map
  label "Your phone" → "Your device".
- **Location tracking:** browser Geolocation API only. `watchPosition` (high accuracy, maximumAge 15 s, timeout
  30 s) runs continuously after the user opts in; positions live in React state and are never sent anywhere. No
  WebSocket, no REST call. watchPosition reports only on movement, so a still device showed "Updated 2 min ago"
  and its fix counted as stale (`STALE_MS` = 2 min) though tracking was on. Now a fresh fix is requested every
  45 s while the page is visible, and when the page becomes visible again. Background tabs still get no updates
  (browser policy). Flight positions (OpenSky) remain REST polling through the backend.
- **Arrival dialog** (`TripCompleteDialog`): auto-opens once per journey (localStorage key with the journey id
  only). Demo journey: when the preview's simulated clock passes the last arrival, with the Simulation badge.
  Live journey: when every active transport leg is CONFIRMED and past its scheduled arrival (checked every
  minute while the page is open), with the Live tag. Content: "Welcome to {destination}!", route, legs, fare
  (booked amounts when every leg has one, else the planned range, else "not known for every leg"), one Rahii line
  as text (the screen's single Rahii character is unchanged), Close and "Plan the return trip" (existing flow;
  hidden on a return trip). Motion is one soft rise, off under reduced motion; no confetti.

## D-032 (2026-12-17): live flight verification (Ignav + SerpApi), two integration fixes
Keys were added by the user to `backend/.env`; `check_config` and the running server's `/readyz` both report
`ignav: configured, serpapi: configured` (values never printed). The user's `uvicorn --reload` server picked up
the keys and code through its reload; it was not killed. No simulated flight provider was added (user's choice).
- **Ignav:** works as built. One real call (DEL→LKO, 2027-01-07): 12 fares, LIVE, e.g. Air India Express IX1263,
  75 min, ₹4,335.
- **SerpApi fix 1 (`gl`):** with `gl=in`, Google Flights answered "hasn't returned any results" even for DEL→LKO,
  which it serves (0 results with `gl=in`; 13 without it; `hl=en` is harmless). `gl` is no longer sent;
  `currency=INR` still prices in rupees. Checked against the SerpApi Google Flights parameter docs (type 2 = one
  way, outbound_date YYYY-MM-DD; the docs do not explain the empty answer).
- **SerpApi fix 2 (empty answer):** that "hasn't returned any results" message was raised as `ProviderRejected`
  (only "no results" was recognised). It now counts as no flights, not a failure.
- **SerpApi timeout:** 8 s → 15 s. Measured 5–14 s for uncached searches; the fallback test timed out at 8 s.
  With Ignav failing first (8 s), the worst case is 23 s, over the 20 s search budget. That segment is then
  "not searched", which the run already reports.
- **Fallback verified live:** Ignav forced to fail → SerpApi BOM→GOI: 14 fares, LIVE, in 10 s.
- **Handoff link fix:** an Ignav fare has no `handoff_url` (its booking links are a separate billable call, made
  from the option page). On a Live journey the leg then had no supplier link, so "Book on supplier site" led
  nowhere and the reference form never appeared. A handoff leg with no URL now stores the handoff card's first link
  (a Google Flights search for that flight and date), and existing rows get the same fallback when read.
- **End to end through the running API (Delhi → Lucknow, all modes):**
  - Live, 2027-01-08: flight segments LIVE (11 fares), 2 of 3 options are flights, provenance summary LIVE.
    Journey `05c94bb9…`: leg IndiGo 6E6304, booking HANDOFF, schedule/price LIVE, `is_simulated` false, supplier
    link present.
  - Demo, 2027-01-09: flight segments LIVE (12 fares), options not simulated (`contains_simulated` false).
    Journey `f646dc0b…`: leg IndiGo 6E6808, schedule/price LIVE, `is_simulated` false, booking mode SIMULATED (a
    demo booking runs in the simulator and its confirmation carries the Simulation badge, rule 3). Real provider
    data is never relabelled SIMULATED. The leg's booking facet keeps the supplier's own word (HANDOFF), copied
    unchanged (rule 2).
- **Quota used by this verification:** Ignav 12 (12/30 today, 12/900 lifetime). SerpApi 3 counted by the app,
  plus 3 direct diagnostic searches outside the app's counter (about 6 of the 200 monthly cap).

## D-033 (2026-12-17): cinematic homepage redesign (user brief, frontend only)
The user asked for a reference-led homepage (cinematic photo hero, editorial headline, floating planner, Explore
India with 20 destinations, Why MargDarshak, a second Rahii, richer footer). Decisions where the brief or the rules
needed a choice:
- **Hero photo:** no free-licence photo of a train on a Himalayan bridge in warm light was found on Commons (searches
  were rate-limited). Used "Nilgiri Queen Crosses a River" (David Brossard, CC BY-SA 2.0): a real Indian mountain
  train on a stone-arched bridge. Captioned honestly ("Nilgiri Mountain Railway, Tamil Nadu"), with a mild warm grade
  in CSS. The photo layer starts behind the header (offset measured once, then by ResizeObserver).
- **Images:** all Wikimedia Commons free licences (CC BY, CC BY-SA, FAL), hot-linked at standard thumbnail widths
  (500/960/1920; Commons now refuses other widths, e.g. 480 returns 400). CSP already allowed upload.wikimedia.org.
  Each photo carries its author and licence on the card. Plain `<img>` with width/height, lazy below the fold, hidden
  on error (the card keeps its navy background and text). All 45 URLs verified 200 image/* on 2026-12-17.
- **Destinations the planner cannot reach:** only 8 of the 20 are covered cities. A card sets the planner's
  destination to the place itself, or to the nearest covered city with a straight-line distance computed from the
  locations table, and says so in a visible note ("MargDarshak doesn't plan to Manali yet… Shimla… about 86 km").
  No prices, ratings or availability on any card.
- **Two Rahii appearances, one Rahii slot:** the hero keeps the single primary `<Rahii>` (speech, poke, announcements,
  D-024). The lower companion card draws the same original character with `RahiiSvg` only: no bubble, no clicks,
  aria-hidden, hidden with the Show setting and still with reduced movement. No seated pose exists, so it stands on
  the existing ledge art. The greeting "Hi! I'm Rahii. Let's plan your next adventure!" is a new app event line
  (RE026, priority 3, welcome/home contexts) in rahii_events.json, so it is picked first and later lines still rotate.
  rahii.json stays the verbatim 50-line source (its tests check that).
- **No emoji:** the brief's "🇮🇳" eyebrow is drawn as a small inline tricolour SVG (frontend rule: no emoji icons).
- **Navigation:** labels Home, My Journeys, Demo Centre, About, Help (Help opens the existing policy assistant). No
  theme switcher or account control exists in the app, so none was added.
- **Planner:** the real `SearchForm`, with two new optional props: `prefill` (destination from a card) and
  `submitLabel` ("Explore Journeys"). Validation, autocomplete, budget, comfort and the submit flow are unchanged.
- **Removed from the home page:** the 3D/SVG India relief map, the clouds and the travel quote. Their CSS is left in
  globals.css because it shares blocks with rules still used elsewhere; a later cleanup can remove it.
- **Tests:** new `e2e/home.spec.ts`; showcase now expects the new headline; the Rahii line test no longer waits for
  the page load event, because the line lasts about 6 s from hydration and the load event now includes the hero photo.

## D-034 (2026-12-17): premium restyle of the other screens (prompts/UI3 reference), user answers
- Palette: keep the dark navy/gold DESIGN.md theme; borrow the reference's composition only (photo banners,
  destination imagery, timelines, editorial headings, a green-and-gold footer). User's choice.
- Scope: restyle existing screens only; add a destination detail page built from the 20-destination data. No Profile,
  Settings, Help Centre, Route Map or Calendar pages (the app has no accounts; settings are Rahii's; help is the policy
  assistant; the map and calendar live inside existing screens). User's choice.
- The reference shows invented prices, names and ratings; none of that is copied.

## D-035 (2026-12-17): Visual modes, the requested hero artwork, stays along the journey

**Visual modes.** A "Look" switch (Minimalist / Cinematic) sits under the mode notice on every page. It is a React
Aria radio group; the choice is stored in localStorage (`md.look`) and set as `<html data-look>` by a tiny inline
script in the root layout before first paint, so there is no flash and switching never reloads or loses state.
Cinematic is the default: forest-green surfaces, ivory ink, antique gold hairlines, serif section headings, page
entrance, animated itinerary rails, card lift on hover, scroll reveals and a light hero parallax (desktop only, CSS
scroll timelines where supported). All motion is off under prefers-reduced-motion and the Rahii "still" setting.
Minimalist is the original quiet navy UI with decorative photography and gradients removed. Both are token and CSS
overrides only; no component behaviour differs. Supersedes D-034's "dark theme only": the user asked for both.

**Hero artwork.** The user named `prompts/UI2/WhatsApp Image 2026-12-15 at 03.05.25.jpeg` for the home background.
It is a full UI mock-up, so only its scenic centre (India relief map, train, plane, route) is used: cropped to
670×625, the "Arrived" status chip painted over with neighbouring terrain so no fake status shows, saved as
`public/scenery/hero-journey.webp` (126 KB). The city labels in the art stay; the caption reads "Illustration of a
sample route, not live data". Source resolution is 1600×900, so the art is shown at most 860 px wide and masked
into the background rather than stretched full-bleed.

**Stays.** The server can attach one stay only when a journey is created; there is no endpoint to add, edit or remove
stays on an existing journey. Adding one would change the schema and booking flow, so it is held for the user's
approval (see PROGRESS.md). Instead, the journey page has "Where you'll stay": one row per stop and the destination,
any number of stays each with check-in, nights/check-out, guests and rooms; add, edit, remove. Stays are kept on the
device (`md.stays.<journeyId>`) and never touch transport legs or bookings. Each stay shows:
- Mapped properties from the existing `/hotels/search` (OpenStreetMap), labelled STATIC plus UNAVAILABLE for price and rooms.
- Provider searches labelled HANDOFF. Booking.com (public search parameters) and Google Hotels open with city,
  dates, guests and rooms filled in. MakeMyTrip, Goibibo, OYO and Agoda open their own sites to search there,
  because no documented public deep-link format was verified for them. None is an integration; no partner or API
  access exists, so no prices, ratings or availability are shown.
- States: Selected (external booking required), Handoff started (set when a provider link is opened), "You marked
  this booked (not verified by MargDarshak)" with an optional reference, and "Couldn't book". Nothing is called
  confirmed by MargDarshak.
The option page's empty "No properties in our map data" state now offers the prefilled provider searches as well.

### D-035a (2026-12-17): Stays on the server (user approved "han krdo")
Stays added on the journey page are now stay legs (`kind='stay'`, mode HOTEL) on the journey, not device storage.
No migration: `journey_legs` already allows stays, and the new provider row `stay_handoff` (HOTEL, HANDOFF only,
not simulated) is upserted from code by `sync_providers_mirror` at startup.
- `POST /journeys/{id}/stays`, `PUT /journeys/{id}/stays/{leg_id}`, `DELETE /journeys/{id}/stays/{leg_id}`; all
  require Idempotency-Key (WRITE). Body: city_id (must be a stop or the destination of the journey), check_in,
  check_out (1–30 nights), guests 1–20, rooms 1–10, optional hotel_id (OSM property in that city; Demo room offers
  as before).
- No property: snapshot from `stay_handoff` with a Booking.com search URL (city, dates, guests, rooms), price and
  availability UNAVAILABLE. With a property: the existing OSM snapshot plus guests/rooms.
- A stay starts NOT_STARTED and is booked like any leg: "Book on supplier site" then the traveller's reference
  (USER_REPORTED), or a simulated room in Demo Mode. Only NOT_STARTED stays can be edited or removed (409
  otherwise: cancel the booking first). Refused while a booking Saga is RUNNING or after the journey finished.
- Removal sets `is_active=false`; journey `end_at` is recomputed from active legs. Transport legs, dependencies and
  bookings are never touched. Added stays get no leg dependency (only the stay created with the journey has one).
- Events STAY_ADDED / STAY_CHANGED / STAY_REMOVED carry the city and nights only.
- Read model: `party {guests, rooms}` on stay legs (additive field).

## D-036 (2026-12-17): Live hotel prices from Google Hotels via SerpApi (user approved)
- New provider `serpapi_hotels` (HOTEL; SEARCH + HANDOFF; not simulated), using the existing SERPAPI_API_KEY.
  Request: engine=google_hotels, q="hotels in <city>, India", check_in_date / check_out_date (YYYY-MM-DD), adults,
  currency=INR, hl=en (parameters from serpapi.com/google-hotels-api). No rooms parameter exists there.
- `GET /hotels/offers?city_id&check_in&check_out&adults` returns up to 12 properties: name, type, hotel class,
  Google rating and review count, per-night and whole-stay price (INR), amenities, other sources with nightly
  price, thumbnail, and the property's own link (else Google's hotel search). Ads are left out.
- Labels: LIVE when fetched for this request, CACHED (with time) for 6 h after; UNAVAILABLE with the reason when
  the key is missing, quota is used up, or the provider fails (never a 5xx to the browser).
- Quota: one SerpApi account, so hotels count against the flights counter and caps (`quota:serpapi_flights`,
  monthly 200 / hourly 40). The UI fetches prices only when the traveller presses "Show live hotel prices".
- Real data in both modes; Demo Mode never relabels it SIMULATED. Prices are not stored on stay legs: a stay is
  still booked on the provider's site and confirmed by the traveller's reference. MakeMyTrip, Goibibo, OYO and Agoda
  remain plain links to their sites (no public API).
- CSP img-src adds *.googleusercontent.com and *.gstatic.com for Google's hotel thumbnails.
- Verified live on 2026-12-17 with one call: Delhi, 2 nights, 2 adults → 20 properties, 12 shown, all priced.
- Cinematic screens (D-035 follow-up): option page gets the destination photo banner and a route_selected quote;
  results get a gold route spine and serif fares; itinerary nodes, tracking panels, calendar items and booking
  cards get Cinematic treatments. CSS only, Minimalist unchanged.

## D-037 (2026-12-17): Signature looks: Indian Travel Journal (Minimalist) and India Afterglow (Cinematic)
- Decision: both looks live in `frontend/app/looks.css` (loaded after globals.css and rahii.css), keyed on
  `html[data-look]`. Minimalist becomes a light parchment journal: parchment tokens, SVG paper grain (~5% multiply),
  generated topographic contours in two page corners, double brass rules over sections, serif chapter numbers on
  About, a drop cap on the About lead, ticket-stub provenance labels (dashed border, side notches by mask, mono
  caps), photos printed with white mats and paper shadows, a parchment map with a forest route and brass accents.
  Photo covers (home hero, banners, footer, Why section) stay dark "islands" so light text keeps its contrast.
  Cinematic becomes India Afterglow: midnight-teal palette, drifting aurora layers and film grain (CSS only),
  a desktop cursor orb, pointer-aware spotlight borders on cards (one rAF-throttled pointermove listener sets
  `--mx/--my`; the border is a radial-gradient border-box), blurred backglow of the same photo behind destination
  and hotel photos, a floating glass header dock, frosted provenance capsules with a breathing dot for LIVE only,
  scroll-timeline parallax on hero photos (desktop, motion allowed, browsers that support `view()`), and an emerald
  map with a lit turquoise route.
- Map: RouteMap draws a graticule, a glow + core route (draw-in animation), origin/destination/stop markers with
  halo and ring, a pulsing device marker, keyboard-selectable stops that show their real arrive/leave times, and a
  legend for start and destination. Everything comes from the existing coordinates and legs; nothing is invented.
- About: sliding-pill look switch (BookOpenText / MoonStars), editorial credits list with mono licence badges
  (licences unchanged; added the Google Hotels via SerpApi row), a dotted ink route connecting the four steps.
- Demo banner: slim sticky strip with a fold button (state per tab in sessionStorage); the disclosure text stays
  visible in both states.
- Motion: everything is inside `prefers-reduced-motion: no-preference` and off with Rahii's Movement setting
  (`data-motion="still"`). Touch devices get no orb and static borders.
- Alternatives: a second stylesheet per page (more duplication), JS-driven aurora (heavier).

## D-038 (2026-12-17): Rahii summoned by the user, nine travel outfits, ambient chatter
- Source study: ONEstopPlacement's Placey (`C:\OneStopPlacement\frontend\components\placey\`, read only) uses
  priority-ranked mode overrides with expiries, pure speech rules (milestone > user > event > ambient; cooldown;
  never while typing, hidden or idle), a queued motion scheduler, and per-mode accessory layers on one body.
  MargDarshak's Rahii already had the equivalent engine (D-024: arbiter, speech rules, ambient, typed events,
  one timer); D-038 adds what was missing and keeps Rahii's own original character and lines.
- Rahii now starts hidden (`rahii:v1` default `hidden: true`). The home hero shows an invitation (compass mark,
  soft glow, one line from the existing quote collection, "Meet Rahii"); summoning stores the choice and Rahii
  arrives in the same spot. A one-time hint appears on the first scroll past the hero (`hintSeen`). The home
  companion card offers the same button when Rahii is hidden. Other screens keep their empty slot.
- Wardrobe: nine outfits drawn on the unchanged canonical body (`character/outfits.tsx`, data in `wardrobe.ts`):
  Explorer, Mountain Buddy, Beach Buddy, Train Traveller, Sky Hopper, Adventure, Sleepy Traveller, Celebration,
  Rainy Day. Only headwear, scarf colour, one back item and one prop change.
- Outfit rules (`engine/outfit.ts`): manual choice > 12 s Celebration after a real milestone (all legs confirmed,
  journey completed, recovery resolved) > Sleepy when idle > screen hint (journey's first active mode; destination
  categories) > page default (plan: Adventure, journey: Train) > Explorer. Rainy Day is manual only: no weather
  data exists, so Rahii never implies rain. Outfit is chosen in the footer's Rahii settings (Automatic + nine).
- Ambient chatter (`engine/chatter.ts`): seven mood pools of 20 original lines (no prices, times, availability or
  booking status), every 4–8 min after the last line, never while typing, with a bubble on screen, in a hidden tab,
  when idle, or while a dialog, busy region, focused form or running booking (`data-rahii-quiet`) is open; at most
  two unprompted lines per page unless the user taps Rahii; no repeat of the last five. The mood follows the outfit.
- `rahii.json` is untouched. Tests: tests/rahii-outfit.test.mts (11), store tests now start from a summoned Rahii;
  e2e tests that check a visible Rahii summon it first, new e2e for the hidden default, summon, hint and outfit.

## D-039 (2026-12-18): Final polish: journey photos, Rahii switched off, calendar card, Espresso & Brass cinematic
- **Journey photos.** Every journey (My Journeys card and journey header) now has a picture, chosen deterministically
  from the destination: (1) the catalogue destination's own photo, (2) `lib/cityPhotos.json`, built by
  `frontend/scripts/build_city_photos.py` from the licensed heritage seed (verified, attributed, hero-suitable,
  landscape images only; best site within 60 km, else within 200 km; deterministic score and tie-break), covering all
  63 cities (53 with a photo of the city itself), (3) MargDarshak's own illustration. Captions say what the picture
  is ("<site>, near <city> (about N km)" or "Illustration"), credits keep author and licence, so a nearby or generic
  picture never passes as the place itself. Shimmer while loading, fixed box (no layout shift), illustration on error.
  Commons thumbnails are referenced on upload.wikimedia.org (thumb.wikimedia.org redirects there).
- **Rahii switched off** by `lib/features.ts` (`RAHII_ENABLED`, on only with `NEXT_PUBLIC_RAHII=on`). Every mount
  (Rahii, hero invitation, scroll hint, companion card, About figure, settings, journey slot) renders nothing and the
  home lower band becomes one column; no code, artwork, lines or `rahii.json` changed. Rahii e2e tests skip with
  the reason; a new e2e asserts no Rahii, invitation, hint, bubble, settings or empty slot on /, /about, /journeys.
- **Calendar card** ("Your journey, on time"): journey summary, reminder chips (the backend's own choices, up to 3,
  used by the .ics file), primary "Add to Google Calendar", secondary "Download travel itinerary (.ics)", single legs
  in a disclosure. Feedback is truthful: opening Google says the event is saved only after Save there; the .ics says
  it downloaded. Same endpoints and de-duplication as D-027. Styled with tokens in both looks.
- **Cinematic palette** changed from Afterglow teal/violet to Midnight Espresso & Warm Brass (base #0E0D0C, card
  #181614, brass #D4A359, live #5C8D76, text #F3EDE4/#9C9388, brass hairline 0.14), emerald undertone and amber
  blooms, grain 2.5 %. Only rules under `html[data-look="cinematic"]` changed.
- **Cinematic-only additions:** time-of-day mood from the real first departure in IST (`lib/mood.ts`: morning 04–11,
  day 11–16, evening 16–20, night; missing or invalid gives neutral); countdown module (30 s tick, paused in a hidden
  tab, hidden when the time is missing or past; no progress bar, since there is no meaningful start point); sticky
  journey bar (IntersectionObserver on the header; title, real countdown, confirmed count; "Add to Calendar" moves
  focus to the calendar card's own actions); boarding-pass perforation on booked legs and an emerald dot only on a
  real, non-demo CONFIRMED booking; a slow light along each leg's own drawn path and a hover ripple on stops; history
  hover illumination; magnetic Fit route / Plan the return trip / Add to Google Calendar (mouse only, ≤3 px).
- **Both looks:** a copy button next to a booking reference ("Copied!" or a clear message if the clipboard is
  blocked). Minimalist otherwise keeps its approved styling; the countdown, bar, perforation, runner and dot are
  `display: none` there.
- Alternatives rejected: random stock photos per journey (not deterministic, not licensed); deleting Rahii (the user
  asked to keep the code); a progress ring on the countdown (no honest start point).

## D-040 (2026-12-18): Cinematic home built on the user's reference artwork
- The user's design `prompts/UI3/MargDarshak_ Discover India's Golden Routes.png` (1505×1045) is the Cinematic home
  background. `frontend/scripts/build_hero_golden.py` keeps everything below the header strip and erases every baked-in
  UI element the page draws for real (look switch, eyebrow, headline, subtitle, quick routes, planner) with a heavily
  blurred, darkened copy of the same picture under a feathered mask, so no text appears twice. The map labels, compass
  and coordinates are illustration and stay; the existing "Illustration of a sample route, not live data" note stays.
  Output: `public/scenery/hero-golden-routes.webp` (1505 px) and `-960.webp`.
- Desktop positions are the reference's, scaled by `--u` = 100vw / 1505 (copy, title size, quick routes, planner). The hero
  grows when the copy needs more room (no clipping at 1024–1280 px). Phones and tablets show the artwork above the copy
  and fade it out before the headline.
- Real components over it: quick routes (Dehradun → Goa, Delhi → Jaipur, Mumbai → Udaipur; city ids from cities.csv)
  fill From and To through the planner's prefill and focus Date; nothing is searched until "Explore Journeys". The round
  arrow opens /destinations. The planner is the existing SearchForm/ChatPanel in one frosted card, with the tabs in its
  heading row. A gold swash sits under "Find your way.".
- Cinematic only: the reference image, quick routes and swash are `display: none` in Minimalist (checked by screenshot).
- The prompt referred to `prompt/UI3/f1`, which does not exist; the image named in the same message was used.

## D-041 (2026-12-18): Latency work before the Singapore deploy
- Checked, no change needed: the DB URL already uses the Supabase pooler in session mode (right for one long-lived
  server); `pool_pre_ping` is off with an idle-only ping and 300 s recycle (D-025); city names are served from the
  reference cache; window-focus refetch is already off.
- Journey read path (about 14 round trips, many in `process_due`) left as is: the reads depend on each other or sit in
  the booking-state core, and after moving the backend next to Supabase each costs about 2–5 ms. Not worth the risk.
- Added: GZip for responses over 1 KB (no endpoint streams); `Cache-Control: public` on session-independent reference
  data (location search 1 h, location detail and heritage backdrops 1 day); TanStack Query default `staleTime` 15 s;
  journey data prefetched on hover or focus of its My Journeys card. Test: tests/unit/test_http_perf.py.

## D-042 (2026-12-20): Demo Centre scenarios start on every corridor
- **Root cause 1 (date):** `nearest_warmed_date` took the earliest cached flight date of *any* route in
  `provider_cache` (ordinary searches fill it too), not the scenario's corridor. On that day the corridor's own
  flights were usually not cached, so no option matched (`NO_MATCHING_OPTION`). Checked on the main DB on
  2026-12-20: the old rule picked 2026-12-24, on which no Dehradun → Bengaluru bus + flight fits; 2026-12-25 does.
- **Root cause 2 (ranking):** ranking keeps one card per route shape, so the simulated bus a scenario needs often lost
  its card to the road estimate on the same shape (raising the card limit did not help).
- **Fix:** `corridor_flight_dates` returns the dates on which every flight segment of the corridor has cached prices
  a search would still serve (same airport pairs and 7-day age rule as `FlightSearch`); up to two such dates are
  tried. `pick_option` takes a fitting card, else the earliest fitting itinerary the engine built (new
  `EngineResult.candidates`, not stored by normal searches), appended after the normal cards as "alternative".
- **Fallback (no fake data):** each flight scenario has a `fallback_option` with the same number of legs, on a
  timetabled train (STATIC timetable, booked through the simulator like every demo leg). It runs only when no cached
  flight fits, and the start event says so (`payload.reason`, shown in the journey history). No simulated flight
  provider was added (D-031/D-032 stand). Rejected: a simulated flight adapter (provider change the user declined);
  bypassing the matcher.
- **Determinism:** scenario searches serve cached flight prices only (`FlightSearch.allow_live = False` on a copy of
  the registry), so starting a scenario never spends live quota and gives the same result for the same cache.
- Tests: `tests/api/test_demo_scenarios.py` (every scenario with and without cached flights, plus each workflow:
  reconciliation to exactly one booking, sold-out recovery, disruption, price-change approval; and the date rule),
  `tests/unit/test_demo_scenario_pick.py`.
- The scenario list on `/demo` reads `demo_scenarios` (seeded by `scripts/seed_demo.py`); the updated descriptions
  appear there after the seed script is run again.

## D-043 (2026-12-20): Plan page loading state
- Root cause: while the trip (search session) loaded, the page rendered one full-width `Skeleton h-40`, a plain dark
  block; requests wait in `whenApiReady` while the backend wakes, so the block could stay for a long time. A running
  search with no progress yet showed another bare `Skeleton h-32`.
- `components/results/PlanLoading.tsx`: placeholders in the page's own layout (route header band, route cards, map)
  plus one status line with the existing route glyph (`.busy-glyph`) and five travel lines rotating every 3.5 s. Screen
  readers hear one steady message (the rotating line is `aria-hidden`); after 15 s a plain "still working" note.
  Pulse and marker stop under reduced motion. Error and not-found keep the existing `ErrorState` with request ID.
- Minimalist: the header band uses the same dark cover tokens as `.plan-hero` in that look; nothing existing changed.

## D-044 (2026-12-20): Backend connection indicator
- Reuses `/api/v1/healthz` (no DB, not rate limited). States: checking (initial, the page loading proves nothing),
  connected, reconnecting (one failed check), unavailable (two in a row), offline (`navigator.onLine` false; the backend
  cannot be judged). A failed API request (client sets `backendAwake=false`) only triggers an immediate check.
- Traffic: one check per 90 s while the tab is visible and connected; 5/10/20/30 s backoff while failing; paused in
  background tabs; re-checked on tab return and on `online`. Timers and listeners are removed on unmount.
- Trade-off: while a tab stays open and visible, the 90 s check keeps a free Render instance from sleeping. Accepted
  (one tiny request; only while someone is looking at the page). Alternative rejected: piggy-backing on API traffic
  only (no status when idle).
- Copy says what was detected (timeout, unreachable, HTTP error, device offline); it never blames the user's internet.

## D-045 (2026-12-20): "How to use Demo Centre" guide; Next dev indicator off
- Collapsible six-step panel above "Start over" on `/demo`, open by default; a collapse is remembered in localStorage
  (`md-demo-guide-closed`, no personal data). Includes the simulated-data disclaimer. Cinematic gets a restrained
  translucent panel; Minimalist uses its own surface tokens.
- `next.config.ts`: `devIndicators: false` (Next 15.5 option; the deprecated object form is not used). Development
  only; build-error overlays still appear.

## D-046 (2026-12-20): httpx request logs off; Future_Resources not published
- httpx/httpcore log every request URL at INFO; SerpApi takes its key as a query parameter, so the key reached
  stdout (and would reach Render's log store). Both loggers are set to WARNING in `configure_logging`; unit test
  added. Alternative (a log filter that rewrites URLs) rejected as more code for the same result.
- `Future_Resources/` and `*.pdf` are gitignored: private presentation material, not part of the app.

## D-047 (2026-12-22): Tests read a committed reference extract, not `data/raw/`
- CI's backend unit step failed (24 errors, 3 failures) because `tests/helpers.py` built stations and airports from the
  gitignored `backend/data/raw/`; the suite passed only on a machine that had the downloads.
- `scripts/build_test_reference.py` writes `tests/fixtures/reference/`: every usable Datameet station (CC0) and Indian
  scheduled airport (OurAirports, public domain), only the fields `load_locations` reads (about 1 MB). `build_rows()`
  takes the folder as a parameter; its default is still `data/raw/`.
- Alternatives rejected: a small station sample (the ranking tests would face fewer competing names), committing the raw
  files (15 MB for these two), downloading in CI (network-dependent tests), skipping when the files are missing.
