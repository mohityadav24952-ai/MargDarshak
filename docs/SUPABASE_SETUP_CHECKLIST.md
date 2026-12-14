# Supabase setup checklist

Tick each box as you go. Details and troubleshooting are in `docs/SETUP_SUPABASE.md`.
Status legend in `USER_ACTION_CHECKLIST.md`: PENDING / READY / VERIFIED.

## Main project `margdarshak` (needed now)
- [ ] <https://supabase.com/dashboard/new> → **New project** → name `margdarshak`, region **Southeast Asia (Singapore)**, Free plan
- [ ] **Generate a password** → saved in my password manager (not in chat, not in git)
- [ ] **Database → Extensions** → `pg_trgm` **on**
- [ ] **Database → Extensions** → `vector` **on**
- [ ] (No PostGIS, no Storage buckets, no Edge Functions: not used)
- [ ] **Connect → Connection String → Session pooler** → copied URI, replaced `[YOUR-PASSWORD]`, added `?sslmode=require`
  - [ ] pasted into `backend\.env` **line 13** `DATABASE_URL=` (no quotes)
  - [ ] pasted into `backend\.env` **line 15** `DATABASE_URL_DIRECT=` (same value)
- [ ] **Project Settings → API** → Project URL
  - [ ] `backend\.env` **line 31** `SUPABASE_URL=` (optional: auth)
  - [ ] `frontend\.env.local` **line 11** `NEXT_PUBLIC_SUPABASE_URL=` (optional: auth)
- [ ] **Project Settings → API Keys** → **Publishable** key (or legacy anon) → `frontend\.env.local` **line 12** `NEXT_PUBLIC_SUPABASE_ANON_KEY=` (optional: auth)
- [ ] Secret / service_role key: **not copied anywhere** (no code needs it)
- [ ] **Authentication → Sign In / Providers** → "Allow anonymous sign-ins" **on** → Save
- [ ] CAPTCHA left **off** (frontend doesn't send a token yet)
- [ ] Generated `SESSION_TOKEN_PEPPER` and `IP_HASH_SALT` (`python -c "import secrets;print(secrets.token_urlsafe(32))"`) → `backend\.env` **lines 26, 27** (optional locally; Render generates them)

## Verify (CMD; migrations and loaders write to your project, so run them when you decide to)
- [ ] Env files exist: `cd /d C:\MargDarshak` then `if not exist backend\.env copy backend\.env.example backend\.env` and `if not exist frontend\.env.local copy frontend\.env.local.example frontend\.env.local`
- [ ] `cd frontend && pnpm check:config` → 0 errors
- [ ] `cd backend && uv run alembic upgrade head` → finishes without error
- [ ] `uv run alembic current` → `0002 (head)`
- [ ] Loaders run: `load_locations.py`, `load_heritage.py` (prints `heritage_sites rows: 2000 (seed rows present: 2000/2000, ...)`), `load_trains.py`, `build_transfer_times.py`, `seed_demo.py`, `ingest_policies.py`
- [ ] `uv run uvicorn app.main:app` → <http://localhost:8000/api/v1/readyz> shows `"db": "ok"`, `"migration": "0002"`
- [ ] **Table Editor** → every table "RLS enabled"

## Test project `margdarshak-test` (later: when running DB tests or CI)
- [ ] **New project** → `margdarshak-test`, Singapore, own generated password
- [ ] Extensions `pg_trgm` and `vector` **on**
- [ ] **Connect → Session pooler** URI → `backend\.env` **line 17** `TEST_DATABASE_URL=` (must differ from `DATABASE_URL`)
- [ ] `cd backend && uv run pytest tests/integration tests/api -q` → runs (instead of skipping)
- [ ] GitHub → repo **Settings → Secrets and variables → Actions** → secret `TEST_DATABASE_URL`
