# PROGRESS.md: resume checkpoint (2026-12-17, session 9)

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

## Session 9d (2026-12-17): cinematic homepage, D-033 (uncommitted)
- Home rebuilt: Commons photo hero behind the header, "India is waiting. Find your way.", primary Rahii on a ledge,
  the real planner ("Plan your journey", "Explore Journeys"), Explore India (8 cards), Why MargDarshak, quiet second
  Rahii, richer footer. New /destinations page (20 destinations, working filters). Cards prefill the planner.
- Files: app/page.tsx, app/destinations/page.tsx, lib/destinations.ts, components/home/*, SearchForm (prefill,
  submitLabel), AppShell (nav labels, footer), PolicyAssistantDrawer (Help), globals.css, rahii_events.json (RE026),
  e2e/home.spec.ts, e2e/showcase.spec.ts, e2e/rahii.spec.ts.
- D-034 restyle (dark theme kept, existing screens only), done so far:
  - /destinations: search by place or state, category filters, empty state; cards open /destinations/[slug].
  - New /destinations/[slug] (20 static pages): photo hero, about, well-known sights, "Plan a journey" (prefills the
    planner, states the gateway city when the place isn't covered), related places.
  - My Journeys: Upcoming / In progress / Completed tabs from stored times, photo cards (the destination's own photo
    only when it's a catalogue city; a plain panel otherwise).
  - Journey page header: banner on the destination's own photo when there is one, with credit.
  - About and Demo Centre: shared PhotoBanner (credited Commons photo); About has a quiet RahiiFigure.
  - Chat: three starter prompts, sent as ordinary chat text through the same request.
  - Footer: forest green and gold, full width, all pages.
  - New shared pieces: PhotoBanner, RahiiFigure, page-head/page-title, seg-tabs, photoForPlace().
- Verified: lint, typecheck, unit 65/65, build, e2e 31 passed / 3 skipped (home, rahii, showcase, smoke, workspace,
  tracking, companion3d). Screens checked by screenshot at 1440 (home also 390 and 360).
- Still to do (D-034 scope): deeper restyle of the plan results cards, option detail timeline, booking cards, trip
  tracking panel and the journey calendar section. They work and keep the current dark styling; nothing is blocked
  on the user. Old hero/map CSS in globals.css is unused and can be removed.

## Session 9c (2026-12-17): live flights verified, D-032 (uncommitted)
- Keys detected (check_config + running server /readyz). Ignav works; SerpApi fixed (no `gl=in`, empty answer is
  not a failure, timeout 15 s); fallback verified live. Handoff flight legs now always have a supplier link.
- Live and Demo searches (Delhi → Lucknow) return real LIVE flights; Demo never relabels them SIMULATED.
- Verified: backend unit 399 passed, ruff clean; DB-backed integration + API 40 passed.
- Quota used: Ignav 12/30 today (12/900 lifetime); SerpApi about 6/200 this month.

## Session 9b (2026-12-17): D-031 (uncommitted)
- Flights: root cause is configuration (no IGNAV/SERPAPI key, empty flight cache); results page now says so.
  Resolved in 9c: the user set both keys (no simulated flights).
- Double Book on confirmed legs (optimistic cache update), "Device location" copy, 45 s location refresh,
  arrival dialog (demo preview + live completion, once per journey).
- Verified: frontend lint, typecheck, unit, build; e2e workspace + tracking + showcase 17/17. No backend change.

## Session 9 (2026-12-17): end-to-end bug report fixes, D-030 (uncommitted)
- Fixed: misleading "Already in progress." (error mapping + lingering errors + travellers guard), handoff link opens
  at once and is not blocked by a Saga, stale idempotency reservations released after 60 s, reference validation
  ("done" rejected; "Mark as booked"), flexible last leg planned with a SAFE margin (no more "0 min spare" on every
  route), city names instead of `city:` ids, honest destination-photo caption + destination first, LLM summary as
  plain text with the card's exact prices, Demo trip preview (simulated clock, client-only).
- Not done as asked, by rule: no lock bypass in Demo Mode (rule 7), no generated PNR for handoff legs (rule 1).
- Verified: backend unit 394 passed, ruff clean; frontend lint, typecheck, unit 65 passed, verification build,
  mocked e2e workspace + showcase passed (new demo-preview step); DB-backed integration + API 40 passed.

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

## Session 9e (2026-12-17): Visual modes, hero artwork, stays along the journey (D-035)
- Look switch (Minimalist / Cinematic) under the mode notice on every page; stored in localStorage, applied before
  paint (lib/look-boot.ts inline script), no reload, no state loss. Cinematic: forest green / ivory / gold tokens,
  serif headings, page entrance, animated itinerary rails, card lift, scroll reveals, desktop hero parallax; all off
  under reduced motion and Rahii "still". Minimalist: original navy UI, decorative photos hidden.
  Files: lib/look.ts, lib/look-boot.ts, components/shell/LookSwitch.tsx, app/layout.tsx, AppShell.tsx, globals.css.
- Home hero now uses the user's image prompts/UI2/WhatsApp Image 2026-12-15 at 03.05.25.jpeg: scenic centre
  cropped, "Arrived" chip removed, public/scenery/hero-journey.webp, captioned as a sample-route illustration.
- Stays: journey page "Where you'll stay" (components/hotels/StayPlanner.tsx, lib/stays.ts): per stop and
  destination, multiple stays, check-in / nights / check-out / guests / rooms, add/edit/remove, OSM properties
  (STATIC + UNAVAILABLE price), provider handoffs (Booking.com and Google Hotels prefilled; MakeMyTrip, Goibibo,
  OYO, Agoda open their sites), states Selected / Handoff started / user-reported booked / couldn't book.
  Option page empty state offers the same prefilled searches. Quotes: TravelQuote in the stays header.
- Tests: new e2e "look switch and stays" in e2e/tracking.spec.ts (passes). Unit 65/65, lint, typecheck, build OK.
  The home Rahii-line e2e (rahii.spec.ts:23) is intermittent under load (2 of 3 in one repeat run); being checked.

- Server-side stays done (user approved; D-035a): POST/PUT/DELETE /journeys/{id}/stays, stay legs booked like any
  leg, provider `stay_handoff` (auto-synced; restart the backend once so the row exists). StayPlanner now uses the
  API. Unit test tests/unit/test_stays.py; API test test_stays_add_edit_remove_and_book_by_handoff.

### Held for the user's approval
- (none) Hotel prices done with SerpApi Google Hotels (D-036, approved).
- Real hotel inventory/prices: needs partner/API access (Booking.com Affiliate/Demand API, Agoda, MakeMyTrip/
  Goibibo partner programmes) and keys. None is available, so only handoffs are shown.

### Still to do
- Deeper Cinematic layouts for plan results cards, option timeline, booking cards, tracking panel (currently get the
  Cinematic palette, surfaces, headings and motion, not new compositions); quotes in more empty states.
- Verification after D-035a (2026-12-17): backend unit 404 passed; ruff clean; stays API test passed on the
  Supabase test project; frontend lint, typecheck, unit 65/65, build OK; e2e tracking (incl. look switch + stays),
  workspace, home, showcase, smoke: 26 passed + 1 browser-teardown error in showcase that passed on rerun (5/5).
  Open: rahii.spec.ts:23 intermittent under load (1 of 4); full DB suite not rerun this session.
  Action for the user: restart the backend once so the `stay_handoff` provider row is created.

## Session 9f (2026-12-17): Live hotel prices (D-036) and Cinematic screens
- Backend: app/providers/hotels/serpapi_hotels.py, hotel_service.offers, GET /hotels/offers, shared SerpApi quota;
  tests tests/unit/providers/test_serpapi_hotels.py (5). One live call verified (Delhi: 12 priced properties).
- Frontend: components/hotels/LiveHotelOffers.tsx (on request; in each stay and on the option page), option page
  photo banner + quote, Cinematic CSS for results, itinerary, tracking, calendar, booking. CSP allows Google thumbs.
- Restart the backend once: new provider rows `stay_handoff` and `serpapi_hotels` are synced at startup.

## Session 9g (2026-12-17): Signature looks (D-037) and Rahii summon, wardrobe, chatter (D-038)
- Done (code): app/looks.css (Journal + Afterglow), Ambient.tsx (aurora/orb/spotlight vars), RouteMap redesign,
  LookSwitch sliding pill, DemoBanner strip, ProvenanceBadge prov-badge/prov-dot, About chapters/route/credits,
  photo backglow vars. Rahii: outfits.tsx + wardrobe.ts (9 outfits, verified in a rendered preview), engine/outfit.ts,
  engine/chatter.ts (7×20 lines), store prefs {hidden: true default, outfit, hintSeen}, temp outfit, chatter timer,
  HeroCompanion.tsx (invitation, summon, scroll hint), RahiiCompanion hidden state, outfit select in RahiiSettings,
  journey outfit hint, data-rahii-quiet during a running booking, lab Wardrobe panel (/rahii-preview).
- Verified (2026-12-17): typecheck clean; lint 0 errors; frontend unit 76/76; production build OK; e2e home,
  rahii, smoke, showcase, tracking, workspace all pass (29 + 16 in two runs, 0 failed), including the new hidden
  default, summon, scroll hint and outfit tests. Screenshots of both looks reviewed (home Rahii off/on desktop and
  mobile, about, destinations, goa, journey, map). Fixed from review: the aurora bled past the viewport (now drifts
  by background position), the cinematic header slid under the notice strip, the hero Rahii reused an old
  `.hero-companion` class (renamed `.hero-rahii`, floating ledge removed), invitation text needed a scrim,
  journal brand word and primary buttons lacked contrast, contours were too strong.
- Still open (no approval needed): deeper per-screen Journal/Afterglow compositions for results cards, booking
  cards and calendar (they use the look tokens and surfaces today); quotes in more empty states; full DB-backed
  backend suite not rerun (no backend change in this session).
- Held for the user: nothing.

## Session 9h (2026-12-18): Final polish (D-039)
- Journey photos: `lib/journeyPhoto.ts`, `lib/cityPhotos.json` (from `scripts/build_city_photos.py`), `components/ui/JourneyImage.tsx`;
  My Journeys cards and the journey header always have a picture (catalogue photo, labelled heritage photo, or the illustration).
- Rahii switched off by `lib/features.ts` (set `NEXT_PUBLIC_RAHII=on` to bring it back); all Rahii code kept.
- Calendar card redesigned (`CalendarPanel.tsx`), same endpoints.
- Cinematic = Midnight Espresso & Warm Brass (`looks.css`); mood (`lib/mood.ts`), `Countdown.tsx`, `JourneyStickyBar.tsx`,
  boarding-pass perforation + live dot + copy reference (`LegBookingCard.tsx`), route light and stop ripple (`RouteMap.tsx`),
  history glow, magnetic CTAs (`Ambient.tsx`).
- Verified: typecheck clean, lint clean, unit 78/78, production build OK; e2e home, smoke, showcase, tracking, workspace, rahii:
  28 passed, 9 skipped (Rahii tests skip while the flag is off), 0 failed. Screenshots of home, journey page, calendar card and
  My Journeys reviewed in both looks; the photo fallback (illustration) was seen working. Copy-button placement was moved after
  the reference text after that run (typecheck and lint rerun only).
- Photo URLs: Wikimedia rate-limited this machine (HTTP 429) during the bulk check, so not all 57 heritage thumbnails were
  re-verified one by one; single checks returned 200, and any failure shows the labelled illustration instead.
- README rewritten at the top (hero, badges, highlights, screenshots in docs/screenshots/ taken with test fixtures).
- Not committed (the user asked for no commit). Next: commit when the user approves; optionally re-check photo URLs later.

## Session 9i (2026-12-18): Cinematic home on the reference artwork (D-040)
- `frontend/scripts/build_hero_golden.py` makes `public/scenery/hero-golden-routes(.webp, -960.webp)` from the user's
  "Discover India's Golden Routes" design with all baked-in UI erased; the Cinematic home uses it as the background.
- Real quick routes (fill From/To, focus Date, no auto search), arrow to /destinations, gold swash, planner as one frosted
  card with tabs in its heading row; positions scaled from the 1505 px reference. Minimalist unchanged (screenshot).
- Screenshots reviewed at 1505, 1280 and 390 px (and Minimalist 1440): no horizontal overflow, no doubled text.
- Not committed. Next: commit when the user approves.

## Session 9j (2026-12-18): Latency work (D-041)
- Done: GZip (backend), Cache-Control on locations and heritage backdrops, test_http_perf.py; frontend default staleTime
  15 s and journey prefetch on card hover/focus. Already fine, unchanged: pooler session mode, idle-only ping, cached
  city names, no refetch on focus. Journey query merging skipped on purpose (see D-041).
- Verified (2026-12-20): backend unit 411/411, ruff clean; frontend lint, typecheck and production build pass.
- User plans to deploy the backend to Render Singapore (same region as Supabase); `render.yaml` region still to set.

## Backlog (future steps, not started)
- **Demo Centre scenarios fail**: FIXED in session 10 (D-042), see below. Original note (logged 2026-12-18): starting any scenario on `/demo` shows "No option
  on this corridor matches the scenario today; try another scenario." (request ID `37d7ee24053c4b76`). Investigate why
  the scenario runner finds no matching itinerary on its corridors (Dehradun → Bengaluru, Delhi → Mumbai,
  Bengaluru → Goa) for today's date: is simulated inventory missing for the current date, or are the matching filters
  too strict? Then add a fallback or date-independent fixture so Demo scenarios work on any day.
- **Plan page loading state** (logged 2026-12-20): replace the empty dark box on `/plan/...` with a skeleton matching
  the page layout, a subtle loader and rotating travel status lines; reduced motion; error, timeout and empty states.
- **Next.js dev indicator** (2026-12-20): hide the floating "N" badge through `next.config` (`devIndicators`), not CSS.
- **Backend connection indicator** (2026-12-20): dot next to the notification bell (Connected / Checking /
  Unavailable + Retry) using the existing health endpoint; light polling, one failed request is not "disconnected".
- **"How to use Demo Centre" panel** (2026-12-20): collapsible six-step guide on `/demo` just above "Delete scenarios",
  open by default for first visits, with the simulated-data disclaimer. Minimalist unchanged; Cinematic restrained.
- Order asked by the user: Demo Centre fix first, then plan loading, dev indicator, connection indicator, guide.

## Session 10 (2026-12-20)
- Phase 1: D-041 verified (frontend lint, typecheck, build; backend 411 unit) and committed locally (457a4ed).
- D-042 Demo Centre: done. Per-corridor cached flight dates, scenario option found beyond the cards, train fallback
  when no flight is cached, cache-only scenario searches. Verified: new DB tests 17/17, unit 414/414, ruff clean;
  dry run on the main DB (no writes): all four scenarios find their scripted option.
- D-043 plan loading state, D-044 connection indicator, D-045 Demo Centre guide + dev indicator off: done and checked
  in the browser (Cinematic and Minimalist; indicator taken through unavailable and back by stopping the backend).
- Manual end-to-end on the main DB: "Lost confirmation" (Delhi → Mumbai) started on a cached IndiGo flight (24 Dec),
  book → "outcome unknown" → reconciled to exactly one confirmation; no live flight call during the start.
- Noticed, not changed (out of scope): scenarios with `hotel: true` add no stay (stays are now handoff-only, D-03x).
- D-046: httpx request-URL logging silenced (SerpApi key was printed in local logs); Future_Resources gitignored.
- Final verification (2026-12-20): backend unit 415/415, ruff clean; DB-backed suite (integration + api) 58/58;
  frontend lint, typecheck, unit 78/78, production build pass; Playwright mocked e2e 25 passed / 13 skipped on the
  full run, the 3 timeouts there (machine under load during a parallel build) re-run green on a quiet machine.
- To do by the user: re-run `scripts/seed_demo.py` so the DB shows the updated scenario descriptions; Render deploy
  (Singapore) still pending; Rahii 3D on hold.
