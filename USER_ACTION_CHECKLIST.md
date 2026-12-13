# USER_ACTION_CHECKLIST.md

Everything below needs your accounts, credentials or judgement. Do it in this order.

- **M** = mandatory for a working deployment.
- **O** = optional improvement.

Secrets go only into `backend/.env` (gitignored), the Render dashboard or GitHub secrets. Never commit them, and never put a backend secret in a `NEXT_PUBLIC_*` variable.

Commands assume bash in the repo root, with `uv` on PATH: `export PATH="$APPDATA/Python/Python314/Scripts:$PATH"`.

---

## 1. Supabase setup

### 1.1 (M) Production project
1. Go to https://supabase.com/dashboard → **New project**. Name it `margdarshak` and pick the region closest to your Render region (e.g. Singapore `ap-southeast-1`). Save the DB password in your password manager.
2. **Database → Extensions:** enable `vector` and `pg_trgm`.
3. **Authentication → Sign In / Providers:** enable **Allow anonymous sign-ins**.
4. **Connect (top bar) → Connection string → Session pooler** (port 5432, IPv4). Copy the URI and append `?sslmode=require`.
   - `backend/.env` → `DATABASE_URL=<session pooler URI>`
   - `backend/.env` → `DATABASE_URL_DIRECT=<same URI>` (Alembic uses it; the direct host is IPv6-only on free)
5. **Project Settings → API:**
   - `backend/.env` → `SUPABASE_URL=https://<ref>.supabase.co`
   - **Project Settings → JWT Keys** (or Legacy JWT secret) → `SUPABASE_JWT_SECRET=<secret>`. Optional: JWKS is tried first.
   - `frontend/.env.local` → `NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co`, `NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon / publishable key>`
   - Do **not** copy the service-role key anywhere in `frontend/`. `SUPABASE_SERVICE_ROLE_KEY` is optional and backend-only; no v1 feature needs it.
6. Generate two random values, e.g. `python -c "import secrets;print(secrets.token_urlsafe(32))"`:
   - `backend/.env` → `SESSION_TOKEN_PEPPER=<random>`
   - `backend/.env` → `IP_HASH_SALT=<random>`

**Verify:** `cd backend && uv run python -c "import asyncio,app.db as d; d.init_engine(); print('engine ok')"` prints `engine ok`.

### 1.2 (M) Test project
1. Create a second free project named `margdarshak-test`, with the same extensions (`vector`, `pg_trgm`).
2. Copy its session-pooler URI → `backend/.env` → `TEST_DATABASE_URL=<uri>`. Tests create and drop their own `t_<random>` schema.

**Verify:** `cd backend && uv run pytest tests/integration tests/api -q`. The 28 currently skipped tests now run. Expect some first-contact fixes: no DB-touching code has run against Postgres yet. Report failures to Claude with the output.

## 2. Database migrations and verification

### 2.1 (M) Schema and reference data, against the production project
Run in this order:
```
cd backend
uv run alembic upgrade head                      # migration 0001: 30 tables + RLS lockdown
uv run python scripts/load_locations.py          # cities, Datameet stations, OurAirports, bus points
uv run python scripts/load_trains.py             # Datameet 2016 timetable (data/raw/ must exist; see docs/DATA_SOURCES.md)
uv run python scripts/build_transfer_times.py
uv run python scripts/fetch_osm_hotels.py        # optional refresh; slow by design (Overpass policy)
uv run python scripts/seed_demo.py               # providers mirror + demo scenarios
uv run python scripts/ingest_policies.py         # policy corpus (embeddings need step 3.3; re-run with --embed-missing later)
```

**Verify:**
- `uv run uvicorn app.main:app` then open http://localhost:8000/api/v1/readyz. Expect `"db": "ok"` and no `migration_mismatch`.
- In Supabase **Table Editor**, every table shows "RLS enabled".
- `tests/api` contains `test_rls_enabled_on_all_tables`.

## 3. API key acquisition
All are free tiers. Put each key in `backend/.env` locally and later in Render (step 8).

| # | Must? | Where | Variable(s) | Notes |
|---|---|---|---|---|
| 3.1 | M (live flights) | https://ignav.com (developer dashboard → API keys) | `IGNAV_API_KEY` | Lifetime cap enforced in code (`IGNAV_LIFETIME_CAP`, `IGNAV_DAILY_CAP`) |
| 3.2 | M (live flights fallback + demo warm-up) | https://serpapi.com/manage-api-key | `SERPAPI_API_KEY` | Free 250/month; code caps at `SERPAPI_MONTHLY_CAP`/`SERPAPI_HOURLY_CAP` |
| 3.3 | M (embeddings + LLM) | https://dash.cloudflare.com → AI → Workers AI → *Use REST API* | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (template "Workers AI") | Embeddings model `@cf/baai/bge-base-en-v1.5` (768-dim) |
| 3.4 | M (primary LLM) | https://console.groq.com/keys | `GROQ_API_KEY` | In Groq settings, enable **Zero Data Retention** if offered |
| 3.5 | O | https://aistudio.google.com/apikey | `GEMINI_API_KEY` | Used only for system-built text (never user text, rule 8) |
| 3.6 | O | https://openrouter.ai/settings/keys | `OPENROUTER_API_KEY` | In **Settings → Privacy**, disable training/data collection; code also sends `data_collection: deny` |

**Verify:**
- `cd backend && uv run python scripts/verify_llm_providers.py`. It makes one tiny call per provider plus one embedding; expect `[ok]` lines.
- Record model IDs, JSON-mode support and the limits you observe in `docs/DECISIONS.md` D-005. If a default model ID is wrong, set `LLM_MODELS_JSON`, e.g. `{"groq":{"default":"<id>","small":"<id>"}}`.
- Flights: `uv run python scripts/warm_flight_cache.py --dry-run`, then without `--dry-run`. This uses about 15 SerpApi calls.

## 4. Provider configuration
- 4.1 (M) Without LLM keys, set `LLM_DISABLED=true`. Everything then uses tested deterministic fallbacks.
- 4.2 (M after 3.3) `uv run python scripts/ingest_policies.py --embed-missing`. **Verify:** a policy question in the app returns `mode=generated` (or `passages_only` when every LLM is down) with citations.
- 4.3 (M, weekly while demoing) `uv run python scripts/warm_flight_cache.py`. Demo scenarios refuse to start (`FLIGHT_CACHE_EMPTY`) without warmed prices, so nothing is invented.
- 4.4 (O) Review the demo corridors (`backend/data/seeds/demo_corridors.yaml`) and the fictional operator names (`backend/data/seeds/sim_operators.yaml`). Ask Claude for any changes.
- 4.5 (O) Airline, bus and hotel cancellation-policy summaries for the RAG corpus. Write your own summaries from public pages into `backend/data/policies/*.md`, using the same front-matter as the existing ones. Keep raw copies in the gitignored `data/policies_raw/`. Claude did not write these because the source texts were not available, and writing them anyway would mean inventing policy.

## 5. OAuth and other approvals
- 5.1 No OAuth app is needed: Supabase anonymous sign-in covers auth, and the backend still supports `X-Session-Token` sessions.
- 5.2 (O) If you later enable email or Google login in Supabase, add the Vercel production URL under **Authentication → URL Configuration → Site URL / Redirect URLs**.
- 5.3 (O) Groq ZDR and OpenRouter data-collection settings: see 3.4 and 3.6.

## 6. Manual testing (local, before deploying)
1. `cd backend && uv run uvicorn app.main:app --reload`, then `cd frontend && pnpm dev`, then open http://localhost:3000.
2. Demo Mode: search Dehradun → Bengaluru. **Expect** at least 3 options, a "Demo inventory, not real buses" group, and train cards labelled "Timetable snapshot (2016)".
3. Live Mode (switch dialog): the same search shows **no** Simulation badge anywhere.
4. Demo centre → each of the 4 scenarios: the flight books as "Demo booking", the failure leads to recovery options, the chosen option executes, and the journey timeline shows every event.
5. Cancel a confirmed demo leg. The approval dialog appears; let it expire (30 min) once and check that approving then fails with `APPROVAL_INVALID` ("This approval expired; nothing was changed.").
6. Download the .ics and import it into a calendar. Titles start with "[Demo]".
7. Policy drawer: ask about train refunds. The answer has citations.
8. Full E2E against the stack: `cd frontend && NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 pnpm build && E2E_API_URL=http://localhost:8000 pnpm exec playwright test`.

## 7. GitHub configuration
1. (M) Create an empty private repo on https://github.com/new, then push:
   `git remote add origin git@github.com:<you>/margdarshak.git && git push -u origin main`
2. (M) **Settings → Secrets and variables → Actions → New repository secret**:
   - `TEST_DATABASE_URL`: the test project URI (step 1.2). This enables the DB tests in `ci.yml`.
   - `DATABASE_URL_DIRECT`: the production URI. Used only by the manual `migrate` workflow.
3. **Verify:** the **Actions** tab shows `ci` green (backend, frontend, e2e jobs).
4. (O) **Settings → Branches**: protect `main` and require the `ci` checks.

## 8. Render deployment (backend)
1. (M) https://dashboard.render.com → **New → Blueprint** → select the repo. Render reads `render.yaml` (service `margdarshak-api`, free plan, 1 worker, health check `/api/v1/healthz`).
2. (M) In the service's **Environment** tab, fill every `sync: false` variable:
   - `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_JWT_SECRET`
   - all keys from step 3
   - `CORS_ORIGINS=https://<your-vercel-domain>`
   - `CORS_ORIGIN_REGEX=^https://margdarshak-.*\.vercel\.app$` (preview deployments; adjust to your Vercel project name)
   - `LLM_MODELS_JSON` / `LLM_DAILY_BUDGETS_JSON`: leave empty for the defaults.
   - `SESSION_TOKEN_PEPPER` and `IP_HASH_SALT` are generated by Render.
3. (M) Run migrations before the first deploy, from your machine (step 2.1) or **GitHub → Actions → migrate → Run workflow**.
4. **Verify:** `https://<service>.onrender.com/api/v1/healthz` returns `{"status":"ok"}`; `/api/v1/readyz` shows db ok and no migration mismatch.
5. (O) Keep-awake (D-003 #4): an external monitor such as UptimeRobot hitting `/api/v1/healthz` every 14 min keeps Render awake. It does **not** stop Supabase's 7-day inactivity pause; open the app once a week or before interviews.

## 9. Vercel deployment (frontend)
1. (M) https://vercel.com/new → import the repo, set **Root Directory** to `frontend`. Next.js is auto-detected and pnpm is picked up from the lockfile.
2. (M) **Settings → Environment Variables** (Production and Preview):
   - `NEXT_PUBLIC_API_BASE_URL=https://<service>.onrender.com`
   - `NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon key>`
3. (M) Redeploy, then copy the production domain back into Render's `CORS_ORIGINS` (step 8.2). Render redeploys automatically.
4. **Verify:** the deployed site loads past the "waking up" screen, the DevTools console has no CSP or CORS errors, and the response headers include `Content-Security-Policy`.

## 10. Production smoke testing
On the deployed URL, in a fresh private window:
1. The wake screen appears, then the landing page with the Demo banner.
2. Demo search Dehradun → Bengaluru gives at least 3 labelled options.
3. Live Mode search shows no Simulation badges.
4. Run the "Bus sells out after the flight is booked" scenario through recovery to Resolved.
5. **Redeploy mid-Saga check (§12.6 step 7):** start a demo booking, trigger **Manual Deploy** on Render, reload the journey page after the restart. The Saga resumes with no duplicate booking: the journey timeline has one confirmation per leg.
6. Policy question with citations; .ics download.
7. Check the Render logs: requests carry `request_id`, and no names, phones or emails appear.
8. (O) Record a 2-minute demo video following `docs/DEMO_SCRIPT.md` as a cold-start fallback.

When you are done, tell Claude which steps passed and paste any failing output. The DB-backed tests are the most likely to need fixes.
