# Supabase setup for MargDarshak (from scratch)

Derived from the code as of 2026-12-14: `backend/app/config.py`, `backend/app/db.py`, `backend/migrations/`,
`backend/app/security/supabase_auth.py`, `frontend/lib/supabase.ts`. Dashboard labels were checked against
Supabase's docs on the same date; Supabase moves menus occasionally. If a label differs, use the search box
at the top of the dashboard. The short tick-list version is `docs/SUPABASE_SETUP_CHECKLIST.md`; every other
credential is in `docs/SETUP_API_KEYS.md`. Commands below are for **Windows CMD** (Command Prompt).

**I (Claude) will not run migrations or loaders against your project.** You run them, or explicitly ask me to,
after the credentials are in place.

**Never paste a password, key or connection string into chat, GitHub or the frontend.**

---

## 1. What MargDarshak uses Supabase for

| Supabase feature | Used? | Where in the code |
|---|---|---|
| Postgres database | **Yes, required** | Every table (migrations `0001`, `0002`). The API does not start without `DATABASE_URL`. |
| Extensions `pg_trgm`, `vector` (pgvector) | **Yes** | Created by migration 0001: place search (trigram) and policy-assistant embeddings (`vector(768)`). |
| PostGIS | **No** | Distances are computed in Python (haversine); no geometry columns. Do not enable it. |
| Auth: anonymous sign-ins | **Optional** | `frontend/lib/supabase.ts` signs in anonymously if the two `NEXT_PUBLIC_SUPABASE_*` values are set. Without them the backend issues its own session tokens, and everything still works. |
| Auth: email, Google, magic links | **No** | Not implemented, so there are no redirect URLs to configure. |
| Storage buckets | **No** | Monument photos are served from Wikimedia Commons with attribution (D-015); mascot models are static files in `frontend/public/mascots/`. Create **no** buckets. |
| Data API (PostgREST) from the browser | **No** | The browser talks only to the FastAPI backend. Every table has RLS on with no policies, and `anon`/`authenticated` are revoked, so the public API can read nothing. |
| Edge Functions, Realtime | **No** | |

## 2. Do you need two projects now?

- **`margdarshak` (main): yes**, before anything else. Migrations, data loading, local runs against real data, and the Render deployment all need it.
- **`margdarshak-test`: not yet.** It is only for the integration/API test suites (`TEST_DATABASE_URL`). Those tests create and drop their own temporary schema, so they must **never** point at the main project; the config check refuses that. Unit tests (243 of them) need no database. Create the test project when you want to run `pytest tests/integration tests/api` or turn on the DB jobs in CI. The free plan allows 2 active projects.

Free-plan note: Supabase pauses a free project after about 7 days without activity. Open the app, or the dashboard, before a demo.

## 3. Create the main project

1. Go to <https://supabase.com/dashboard> and sign in (GitHub sign-in is fine). Direct link to the form: <https://supabase.com/dashboard/new>.
2. Click **New project**. Choose your organization (the free one is created automatically).
3. Fill in:
   - **Name:** `margdarshak`
   - **Database password:** click **Generate a password**, then save it in your password manager **now**. Supabase does not show it again (you can reset it later from **Connect** or **Database Settings**). The form shows a strength meter and expects a strong password; Supabase's current minimum rules were not on any page I could read, so the generated one is the safe choice. It is letters and digits only, so it needs **no URL encoding**. If you type your own, keep to letters and digits, or percent-encode it (§5).
   - **Region:** **Southeast Asia (Singapore)** (`ap-southeast-1`). It is the closest region to India and matches a Render Singapore service. Supabase: "Once you select a region for your project, you cannot change it."
   - Leave any **Security** options (Data API, automatic RLS) at their defaults; the migrations lock every table themselves.
   - **Plan:** Free.
4. Click **Create new project** and wait 1–2 minutes until the dashboard opens.

Repeat later for `margdarshak-test`: same region, its own generated password.

## 4. Turn on the two extensions

The first migration runs `CREATE EXTENSION IF NOT EXISTS pg_trgm` and `... vector`. Turning them on in the dashboard first avoids permission surprises:

1. Left sidebar → **Database** → **Extensions**.
2. Search `pg_trgm` → toggle **on** (schema: keep the default `extensions`).
3. Search `vector` → toggle **on**.
4. Do **not** enable `postgis` or anything else.

## 5. Copy the credentials

| Value | Dashboard location | Variable | File | Secret? |
|---|---|---|---|---|
| Session pooler connection string | Top bar **Connect** → **Connection String** tab → Method/Type **Session pooler** → copy the URI | `DATABASE_URL` (line 13) **and** `DATABASE_URL_DIRECT` (line 15) | `backend/.env` (later: Render) | **Secret** (contains the DB password) |
| Project URL `https://<ref>.supabase.co` | **Project Settings** → **API** (or **Data API**) → Project URL | `SUPABASE_URL` (line 31) | `backend/.env` | Not secret, but backend only |
| Same Project URL | same | `NEXT_PUBLIC_SUPABASE_URL` (line 11) | `frontend/.env.local` (later: Vercel) | Public |
| Publishable key `sb_publishable_...` (or legacy **anon** key) | **Project Settings** → **API Keys** | `NEXT_PUBLIC_SUPABASE_ANON_KEY` (line 12) | `frontend/.env.local` (later: Vercel) | Public by design |
| Secret key `sb_secret_...` / legacy **service_role** | **Project Settings** → **API Keys** | *none*: no code uses it; leave `SUPABASE_SERVICE_ROLE_KEY` (line 36) **empty** | **nowhere** | **Highly secret**, never in the frontend |
| Legacy JWT secret | **Project Settings** → **JWT Keys** → Legacy JWT secret | `SUPABASE_JWT_SECRET` (line 33, optional, leave empty) | `backend/.env` | Secret |
| Test project session pooler URI | in `margdarshak-test`: **Connect** → Session pooler | `TEST_DATABASE_URL` (line 17) | `backend/.env` (later: GitHub secret) | Secret |

Line numbers are those of `backend/.env.example` / `frontend/.env.local.example`, which your `.env` files are
copies of. Paste each value right after `=`, with **no quotes and no spaces**. Create the files first (CMD):
```
cd /d C:\MargDarshak
if not exist backend\.env copy backend\.env.example backend\.env
if not exist frontend\.env.local copy frontend\.env.local.example frontend\.env.local
```

Notes:
- **Which mode and port:** in the **Connect** dialog pick **Session pooler** (port **5432**). Not **Direct connection** and not **Transaction pooler** (port 6543).
- **Why the session pooler:** the direct host `db.<ref>.supabase.co` is IPv6-only on the free plan. Render's free service and many home networks are IPv4-only. The session pooler (`aws-0-ap-southeast-1.pooler.supabase.com:5432`, user `postgres.<ref>`) works over IPv4 and supports everything the app does. Do **not** use the *transaction* pooler (port **6543**): migrations and prepared statements need session mode.
- **The URI:** replace `[YOUR-PASSWORD]` with your password, then add `?sslmode=require` at the end. It should look like
  `postgresql://postgres.abcdefghijklmnopqrst:<password>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require`
- **Special characters in the password:** characters like `@ # / : ? %` break URLs. Either reset to a generated letters-and-digits password, or percent-encode them: `@`→`%40`, `#`→`%23`, `/`→`%2F`, `:`→`%3A`, `?`→`%3F`, `%`→`%25`. The config check detects an unencoded `@`.
- **Keys:** Supabase is replacing the legacy `anon`/`service_role` JWT keys with publishable/secret keys, and plans to deprecate the legacy ones in early 2027. The code accepts either form in `NEXT_PUBLIC_SUPABASE_ANON_KEY`; prefer the **publishable** key. Backend token verification uses the project's public JWKS (`<SUPABASE_URL>/auth/v1/.well-known/jwks.json`), so `SUPABASE_JWT_SECRET` is only a legacy fallback.

Generate the two backend secrets locally (they are not Supabase values):
```
python -c "import secrets;print(secrets.token_urlsafe(32))"
```
Run it twice: once for `SESSION_TOKEN_PEPPER` (line 26), once for `IP_HASH_SALT` (line 27), both in `backend/.env`. Optional locally (development has defaults); required in production, where Render generates them for you.

## 6. Authentication settings

The only sign-in method in the code is **anonymous sign-in** (`supabase.auth.signInAnonymously()`), used when the frontend has the Supabase URL and key.

1. **Authentication** → **Sign In / Providers** (dashboard link: `https://supabase.com/dashboard/project/_/auth/providers`).
2. Turn **on** "Allow anonymous sign-ins". Save.
3. Leave email confirmation and all other providers as they are; nothing uses them.
4. **CAPTCHA:** Supabase recommends it against abuse of anonymous sign-in, but the frontend does not send a CAPTCHA token yet, so enabling it would break sign-in. Leave it **off** for now; this is recorded as a follow-up.
5. **Rate limits** (**Authentication** → **Rate Limits**): the default anonymous sign-in limit, per Supabase docs, is 30 per hour per IP. Keep it.
6. **URL Configuration** (Site URL / Redirect URLs): not used by anonymous sign-in. Optionally set **Site URL** to your Vercel URL once deployed. Add redirect URLs only if email or Google login is added later: `http://localhost:3000/**` and `https://<your-vercel-domain>/**`.

Without step 2 the app still works: the frontend falls back to backend session tokens.

## 7. Create the tables (migrations)

Use **Alembic from your machine**, not the SQL Editor: Alembic also records the version, which `/api/v1/readyz` checks.

```
cd /d C:\MargDarshak\backend
set "PATH=%APPDATA%\Python\Python314\Scripts;%PATH%"
uv run alembic upgrade head
```
This applies, in order:
1. `0001`: extensions, 30 application tables, row-level-security lockdown.
2. `0002`: `heritage_sites` (monument library for destination backdrops), RLS on.

Then load reference data (order matters):
```
uv run python scripts/load_locations.py      # cities, stations, airports, bus points
uv run python scripts/load_heritage.py       # 2,000 monuments with Commons photo metadata
uv run python scripts/load_trains.py         # timetable snapshot (needs data/raw/, see docs/DATA_SOURCES.md)
uv run python scripts/build_transfer_times.py
uv run python scripts/seed_demo.py           # demo scenarios + provider mirror
uv run python scripts/ingest_policies.py     # policy assistant corpus
```
All loaders are idempotent (upserts), so re-running is safe.

**SQL Editor fallback** (only if Alembic cannot connect from your network): **SQL Editor** → **New query** → paste the whole of `backend/migrations/sql/0001_initial.sql` → **Run**, then do the same with `0002_heritage_sites.sql`. Afterwards, from a machine where Alembic works, run `uv run alembic stamp head` so the version is recorded.

## 8. Test the connection

1. `cd /d C:\MargDarshak\frontend && pnpm check:config`: checks the shape of every value without printing it. Fix any `ERROR`.
2. `cd /d C:\MargDarshak\backend && uv run alembic current` prints `0002 (head)` after migrating.
3. `cd /d C:\MargDarshak\backend && uv run uvicorn app.main:app`, then open <http://localhost:8000/api/v1/readyz>. Expect `"db": "ok"`, `"migration": "0002"` and `"status": "ok"`.
4. In the dashboard, **Table Editor**: every table shows "RLS enabled"; `heritage_sites` has 2,000 rows and `locations` has rows.

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `could not translate host name "db.<ref>.supabase.co"` / network unreachable | Direct host is IPv6-only | Use the **Session pooler** URI |
| `password authentication failed` | Wrong password, or `[YOUR-PASSWORD]` still in the URI | Reset under **Connect** → Reset database password; paste again |
| `invalid port` / odd parsing errors | Special characters in the password | Percent-encode them (section 5) |
| `prepared statement ... does not exist` | Transaction pooler (6543) | Use port **5432** (session) |
| `permission denied to create extension` | Extensions not enabled | Section 4 |
| `/readyz` says `migration_mismatch` | Migrations not run (or old) | `uv run alembic upgrade head` |
| Project unreachable after a quiet week | Free project paused | Dashboard → **Restore project** |
