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
