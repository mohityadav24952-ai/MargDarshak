# USER_ACTION_CHECKLIST.md

Actions that need **your** accounts, passwords or decisions. Claude cannot do these and never needs to see the
values. Status: **PENDING** (not done), **READY** (done, not tested), **VERIFIED** (tested; say how).
Nothing below is marked VERIFIED because nothing has been tested with real credentials yet.

Before anything else, once (**CMD**; never overwrites existing files):
```
cd /d C:\MargDarshak
if not exist backend\.env copy backend\.env.example backend\.env
if not exist frontend\.env.local copy frontend\.env.local.example frontend\.env.local
```
After each step: `cd /d C:\MargDarshak\frontend && pnpm check:config` (validates shape and presence; never prints values; no network).
Line numbers below are those of the `.example` files your copies came from. Paste after `=`, no quotes.

**What you need for what**
| Goal | Steps |
|---|---|
| First local launch (Demo Mode) | A1, B1–B3, B7 |
| Database-backed functionality | same (B7 loads the data) |
| Live AI | A2 and/or A3 (+ optional A4, A5), then B8 |
| Live flight search | A6 and/or A7 |
| Automated integration tests | B9 |
| Production deployment only | A8, C1–C6 |
| Optional | B4–B6 (Supabase anonymous sign-in), D (3D companions) |

Guides: `docs/SETUP_SUPABASE.md`, `docs/SUPABASE_SETUP_CHECKLIST.md`, `docs/SETUP_API_KEYS.md`,
`docs/LLM_PROVIDER_STRATEGY.md`, `docs/DEPLOYMENT_ENV_SETUP.md`.

---

## A. Accounts and API keys

| # | Action | Website → clicks | Copy | Variable → file | Verify | Status |
|---|---|---|---|---|---|---|
| A1 | Supabase account | <https://supabase.com/dashboard> → sign up (GitHub OK) | – | – | You see the dashboard | DONE |
| A2 | Groq key (recommended) | <https://console.groq.com/keys> → **Create API Key** → name `margdarshak-local` → Submit | key `gsk_…` (shown once) | `GROQ_API_KEY` → `backend\.env` line 50 | `pnpm check:config` ok → then B8 | PENDING |
| A3 | Cloudflare Workers AI (recommended) | <https://dash.cloudflare.com> → **AI → Workers AI → Use REST API → Create a Workers AI API Token → Create API Token → Copy**; copy **Account ID** on the same page | token + 32-hex Account ID | `CLOUDFLARE_ACCOUNT_ID` line 52, `CLOUDFLARE_API_TOKEN` line 53 → `backend\.env` | check:config ok → B8 | PENDING |
| A4 | Gemini key (optional; one account only) | <https://aistudio.google.com> → **Get API key → Create API key** → project `margdarshak` | key `AIza…` | `GEMINI_API_KEY` → `backend\.env` line 54 | check:config ok → B8 | PENDING |
| A5 | OpenRouter key (optional) | <https://openrouter.ai> → **Settings → Privacy** (disallow training) → **Keys → Create Key** | key `sk-or-…` | `OPENROUTER_API_KEY` → `backend\.env` line 55 | check:config ok → B8 | PENDING |
| A6 | SerpApi (Live flights; demo price warm-up) | <https://serpapi.com> → register → <https://serpapi.com/manage-api-key> | Private API Key | `SERPAPI_API_KEY` → `backend\.env` line 40 | `uv run python scripts/warm_flight_cache.py --dry-run` | PENDING |
| A7 | Ignav (Live flights; 1,000 free requests **once**, no card) | <https://ignav.com/signup> → sign up → dashboard → API key | key | `IGNAV_API_KEY` → `backend\.env` line 39 | `/api/v1/readyz` → `ignav: configured` | PENDING |
| A8 | Session secrets | run `python -c "import secrets;print(secrets.token_urlsafe(32))"` twice | 2 random strings | `SESSION_TOKEN_PEPPER` line 26, `IP_HASH_SALT` line 27 → `backend\.env` (Render generates its own) | check:config ok | PENDING |

Not needed: Alibaba Qwen, SambaNova, xAI (see the strategy doc), Duffel, any maps API, Supabase service-role key.

## B. Supabase Dashboard actions (main project)

| # | Action | Dashboard path | Copy → variable → file | Verify | Status |
|---|---|---|---|---|---|
| B1 | Create project `margdarshak` (<https://supabase.com/dashboard/new>), region Southeast Asia (Singapore), Session pooler later, **generated** password saved in a password manager | **New project** | – | Project opens | DONE |
| B2 | Enable extensions `pg_trgm` and `vector` (not PostGIS) | **Database → Extensions** | – | both toggled on | DONE |
| B3 | Session pooler URI (port 5432), `[YOUR-PASSWORD]` replaced, `?sslmode=require` appended | top bar **Connect → Connection String → Session pooler** | → `DATABASE_URL` line 13 and `DATABASE_URL_DIRECT` line 15 → `backend\.env` | check:config: `Supabase session pooler` | DONE |
| B4 | Project URL | **Project Settings → API** | → `SUPABASE_URL` (`backend\.env` line 31) and `NEXT_PUBLIC_SUPABASE_URL` (`frontend\.env.local` line 11) | check:config: URLs match | PENDING |
| B5 | Publishable key (or legacy anon) | **Project Settings → API Keys** | → `NEXT_PUBLIC_SUPABASE_ANON_KEY` → `frontend\.env.local` line 12 | check:config: `public anon/publishable key` | PENDING |
| B6 | Allow anonymous sign-ins (leave CAPTCHA off) | **Authentication → Sign In / Providers** | – | toggle on | PENDING |
| B7 | Migrate + load data (**writes to your project; your decision**) | CMD: `cd /d C:\MargDarshak\backend && uv run alembic upgrade head` then `load_locations.py`, `load_heritage.py`, `load_trains.py`, `build_transfer_times.py`, `seed_demo.py`, `ingest_policies.py` (each `uv run python scripts/<name>`) | – | `uv run alembic current` → `0002 (head)`; `/api/v1/readyz` → db ok, migration 0002 | DONE |
| B8 | Test AI keys (**spends ~5 free calls**) | CMD: `cd /d C:\MargDarshak\backend && uv run python scripts/verify_llm_providers.py` | – | `[ok]` per provider; then `uv run python scripts/ingest_policies.py --embed-missing` | PENDING |
| B9 | (Later) test project `margdarshak-test`, same extensions | **New project** → **Connect → Session pooler** | → `TEST_DATABASE_URL` → `backend\.env` line 17 (+ GitHub secret) | `uv run pytest tests/integration tests/api -q` runs | PENDING |

No storage buckets, Edge Functions or redirect URLs are needed.

## C. Deployment (later)

| # | Action | Where → clicks | Values | Verify | Status |
|---|---|---|---|---|---|
| C1 | Push to a private GitHub repo | <https://github.com/new> → `git remote add origin …; git push -u origin main` | – | repo shows the code, no `.env` files | PENDING |
| C2 | GitHub Actions secrets | repo **Settings → Secrets and variables → Actions → New repository secret** | `TEST_DATABASE_URL`, `DATABASE_URL_DIRECT` | **Actions** tab: `ci` green | PENDING |
| C3 | Render backend | <https://dashboard.render.com> → **New → Blueprint** → repo → **Apply**; **Environment**: fill `DATABASE_URL`, `CORS_ORIGINS`, keys → **Save, rebuild, and deploy** | see `docs/DEPLOYMENT_ENV_SETUP.md` §1 | `/api/v1/healthz` ok; `/api/v1/readyz` db ok, migration 0002 | PENDING |
| C4 | Vercel frontend | <https://vercel.com/new> → repo → Root Directory `frontend`; **Settings → Environment Variables** (Production + Preview): `NEXT_PUBLIC_API_BASE_URL`, optional Supabase pair → **Redeploy** | Render URL | site loads past "waking up"; no CORS/CSP errors in the console | PENDING |
| C5 | Connect the two | Render `CORS_ORIGINS` = Vercel domain; optional `CORS_ORIGIN_REGEX` for previews → deploy | Vercel URL | Demo search works on the live site | PENDING |
| C6 | Production smoke test | private window on the Vercel URL: Demo search Dehradun → Bengaluru; Live Mode shows no Simulation badges; Demo centre scenario through recovery; mid-Saga redeploy resumes without duplicates | – | write down what passed | PENDING |

## D. 3D companions (optional; details in `docs/MASCOT_TOOLCHAIN_SETUP.md`)

| # | Action | Where / command | Verify | Status |
|---|---|---|---|---|
| D1 | Decide: commission an artist (recommended) or build in Blender | brief = `docs/MASCOT_ASSETS.md` §2 + `prompts/UI` images | – | PENDING |
| D2 | (Blender route) install Blender; note 5.9 GB RAM < 8 GB minimum | CMD: `winget install --id BlenderFoundation.Blender -e` | Blender opens | PENDING |
| D3 | (Blender route) MCP for Blender add-on + registration, telemetry off, safe mode on | toolchain doc §2 (two commands, pinned to reviewed v2.6.1) | `/mcp` in Claude Code shows `blender` connected | PENDING |
| D4 | Mixamo sign-in (Adobe ID), auto-rig Panda + Meowchu body, download clips | <https://www.mixamo.com> → Upload Character → clip list in toolchain doc §3 | FBX files saved locally | PENDING |
| D5 | Export GLB, compress, check | `pnpm dlx @gltf-transform/cli optimize … --compress meshopt` then `cd frontend && pnpm mascot:check` | 0 errors | PENDING |
| D6 | Enable in app | `frontend\public\mascots\manifest.json` → `"glb": "/mascots/rahii.glb"` | `pnpm build && pnpm exec playwright test e2e/companion3d.spec.ts` | PENDING |

---

## Appendix: manual checks once the database is connected
1. CMD window 1: `cd /d C:\MargDarshak\backend && uv run uvicorn app.main:app --reload`; window 2: `cd /d C:\MargDarshak\frontend && pnpm dev` → <http://localhost:3000>.
2. Demo: Dehradun → Bengaluru. Expect labelled options, a "Demo inventory" group, the destination monument backdrop with photo credit, and the route map.
3. Live Mode: no Simulation badge anywhere.
4. Demo centre: each scenario books, fails, recovers; the journey timeline shows every event.
5. Cancel a confirmed demo leg: the approval dialog appears; an expired approval fails with `APPROVAL_INVALID`.
6. `.ics` download titles start with "[Demo]".
7. Policy drawer: train refund question answered with citations.
8. Full E2E against the stack (CMD): `cd /d C:\MargDarshak\frontend && set NEXT_PUBLIC_API_BASE_URL=http://localhost:8000&& pnpm build && set E2E_API_URL=http://localhost:8000&& pnpm exec playwright test`.

Also optional: curate airline/bus/hotel policy summaries in `backend/data/policies/*.md` (your own words; raw pages stay in the git-ignored `data/policies_raw/`), and review `backend/data/seeds/demo_corridors.yaml`.

When done, tell Claude which steps passed and paste any failing output (never values).
