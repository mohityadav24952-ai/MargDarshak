# PROGRESS.md: resume checkpoint (2026-12-14, session 5)

Resume rule: read this file, then `CLAUDE.md`, `docs/DECISIONS.md` (D-015…D-018) and `USER_ACTION_CHECKLIST.md`.

Tooling:
- `uv` is at `%APPDATA%\Python\Python314\Scripts`.
- pnpm 9 and Node 24 are installed; Playwright uses the installed Chrome.
- Offline config check: `cd frontend && pnpm check:config`.

## Phase status
| Area | Status |
|---|---|
| P0–P8 | Code complete, committed on `main` (not pushed) |
| Session 4 (uncommitted) | Heritage library + backdrop engine (D-015), companions + editorial UI + route map (D-016), quotes/dialogue (D-017), provider defaults/router reliability + config check + setup docs (D-018) |
| P9 contingency | Not started |

## Session 4 deliverables
- **Heritage:** HF ASI dataset (4,057 rows) + Wikidata + Commons → `backend/data/seeds/heritage_sites.json` (2,000 sites, 1,967 photos), migration 0002, loader (dry-run verified), selection engine + `GET /heritage/backdrops`, image analysis, image manifest CSV. Docs: `docs/MONUMENT_*.md`, `docs/DYNAMIC_BACKGROUND_ENGINE.md`.
- **UI:** planner bar, destination backdrop with caption and photo credit, companion picker (Rahii/Panda/Meowchu, SVG; 3D slot ready), contextual dialogue on home/plan/journey/recovery, travel quote, agent activity panel, SVG route map. Screenshots: `frontend/test-results/showcase/` (mocked API).
- **Content:** 350 original entries in `resources/content/`; `docs/CONTENT.md`.
- **Setup:** `docs/SETUP_API_KEYS.md`, `SETUP_SUPABASE.md`, `SUPABASE_SETUP_CHECKLIST.md`, `DEPLOYMENT_ENV_SETUP.md`, `LLM_PROVIDER_STRATEGY.md`; `.env.example` files; `USER_ACTION_CHECKLIST.md` (A/B/C with statuses).

## Session 5 deliverables (D-019)
- **Setup guides** rewritten with exact `.env` line numbers, Windows CMD commands and per-goal tiers: `docs/SETUP_API_KEYS.md`, `SETUP_SUPABASE.md`, `SUPABASE_SETUP_CHECKLIST.md`, `USER_ACTION_CHECKLIST.md` (new section D for 3D). Ignav check fixed to `/readyz`.
- **3D companions:** `Companion3D.tsx` (crossfades, one-shot clips, blink morph, Meshopt, disposal, ≥72 px, one canvas per screen); CSP `'wasm-unsafe-eval'`; `pnpm mascot:check`; browser test `e2e/companion3d.spec.ts` with a CC0 test robot. Docs: `docs/MASCOT_TOOLCHAIN_SETUP.md`, `docs/MASCOT_ASSETS.md`. Blender / MCP for Blender reviewed but **not installed** (5.9 GB RAM < 8 GB minimum; user decision). Mixamo needs the user's Adobe ID. Rive not adopted. **No character models exist yet.**
- Heritage image analysis still running in the background (1,000/1,967 at last check); reorder, manifest and fixtures follow when it finishes.
- Session 5 checks: typecheck, lint, build clean; `pnpm test:unit` 13/13; Playwright 11/11 (smoke 4, showcase 4, companion3d 3).

## Verification (this session)
- Backend unit tests: see the final report of session 4 (all passing at last run); ruff clean. DB/API tests still skipped (no `TEST_DATABASE_URL`).
- Frontend: typecheck, lint, build clean; `pnpm test:unit` 10/10; Playwright smoke 4/4 + showcase 4/4 (mocked API).

## Exact next task
1. Supabase main project is live (A1, B1–B3, B7 done 2026-12-14; D-020): migrations at 0002, all loaders run, `/api/v1/readyz` ok. Next: user creates the test project and sets `TEST_DATABASE_URL`, then run `uv run pytest tests/api tests/integration -q` and fix first-contact issues. Optional: B4–B6, A2–A4 + B8, then `ingest_policies.py --embed-missing`.
2. Commit session 4 in reviewable commits (heritage / UI / content / setup), once the user asks.
3. Manual review of the first photo for the top ~150 destinations (`data/seeds/heritage_image_manifest.csv`).
4. Pending decisions for the user: GLB mascot models (`USER_ACTION_CHECKLIST.md` D1–D6); WebP/AVIF self-hosting (new storage service); state-protected monument source (Jaipur's Hawa Mahal etc.); CAPTCHA for anonymous sign-in (needs frontend token support).

## Blockers (all on the user)
No Supabase test project (`TEST_DATABASE_URL`); no provider keys; no GitHub remote; not deployed.
