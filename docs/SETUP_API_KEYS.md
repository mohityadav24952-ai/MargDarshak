# API keys and credentials: exact setup

Checked against the code (`backend/app/config.py`, `backend/app/config_check.py`, provider modules,
`frontend/lib/constants.ts`) and the official provider pages on **2026-12-14**. Line numbers refer to the
example files as they are now. Your `backend/.env` and `frontend/.env.local` are copies of them, so the lines
match as long as you don't reorder the files.

**Never paste keys into chat, GitHub, screenshots or a `NEXT_PUBLIC_*` variable.** Provider keys live only in
`backend/.env` (later in Render). Nothing in this guide needs a purchase.

---

## 0. What you need, by goal

| Goal | Credentials needed | Where |
|---|---|---|
| **1. First local launch (Demo Mode)** | `DATABASE_URL`, `DATABASE_URL_DIRECT` (Supabase project `margdarshak`) | `backend/.env` lines 13, 15 |
| **2. Database-backed features** (searches, journeys, bookings, monuments, policy search) | same as 1, plus running migrations + loaders once (§5) | — |
| **3. Live AI** (chat understanding, explanations, policy answers) | at least `GROQ_API_KEY`; recommended also `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN`; optional `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | lines 50, 52, 53, 54, 55 |
| **4. Live flight search** (Live Mode) | `SERPAPI_API_KEY` and/or `IGNAV_API_KEY` | lines 40, 39 |
| **5. Automated integration tests** | `TEST_DATABASE_URL` (second project `margdarshak-test`) | line 17 |
| **6. Production deployment only** | `SESSION_TOKEN_PEPPER`, `IP_HASH_SALT` (Render generates them), `CORS_ORIGINS` = Vercel URL; Vercel: `NEXT_PUBLIC_API_BASE_URL` | lines 26, 27, 21; frontend line 8 |
| Optional at any time | Supabase anonymous sign-in: `SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY` | backend 31; frontend 11, 12 |

Demo Mode needs **no API keys**: simulated buses, hotel rooms and bookings, timetable-snapshot trains, the
map, heritage photos and the companions all work with just the database. Without AI keys every AI task uses
its tested non-AI fallback. Without flight keys, Live Mode shows flights as unavailable or a booking handoff;
nothing is invented.

**Never needed:** `SUPABASE_SERVICE_ROLE_KEY` (line 36; no code uses it, leave it empty), `SUPABASE_JWT_SECRET`
(line 33; legacy fallback only), any maps key, Alibaba/SambaNova/xAI. A Gemini, ChatGPT or other **consumer
AI subscription does not include API credits**; API keys are separate.

---

## 1. Create the files (Windows CMD)

Open **Command Prompt** (not PowerShell) and run:
```
cd /d C:\MargDarshak
if not exist backend\.env copy backend\.env.example backend\.env
if not exist frontend\.env.local copy frontend\.env.local.example frontend\.env.local
```
These commands never overwrite an existing file. Open the files in VS Code: `code backend\.env frontend\.env.local`.

**Value format, all variables:** paste right after `=`, with **no quotes**, **no spaces** around `=` and nothing after the value.
- Database URLs: if the password contains `@ # / : ? % [ ]`, percent-encode those characters (`@`→`%40`, `#`→`%23`, `/`→`%2F`, `:`→`%3A`, `?`→`%3F`, `%`→`%25`). Simpler: use Supabase's **Generate a password** (letters and digits only).
- JSON settings (lines 61, 64): one line, double quotes inside, e.g. `LLM_DAILY_BUDGETS_JSON={"gemini":0}`.

## 2. Check without exposing anything
```
cd /d C:\MargDarshak\frontend
pnpm check:config
pnpm check:config --target production
```
It prints `ok / WARN / ERROR / -` per variable and a readiness summary. It never prints a value, makes no
network call and spends no quota. Exit code 1 means something blocks the chosen target.

---

## 3. Every credential

### 3.1 Supabase database: **required (goal 1)**
1. Website: <https://supabase.com/dashboard>. Full steps in `docs/SETUP_SUPABASE.md` §3–5.
2. Create the project `margdarshak`, region **Southeast Asia (Singapore)** `ap-southeast-1` (permanent, it can't be changed later), and use **Generate a password**.
3. Top bar **Connect** → **Connection String** → choose **Session pooler** (port **5432**, IPv4). Not "Direct" (IPv6-only on free), not "Transaction pooler" (port 6543).
4. Copy the URI, replace `[YOUR-PASSWORD]` with your password, and append `?sslmode=require`:
   `postgresql://postgres.<ref>:<password>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require`

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `DATABASE_URL` | `backend\.env` | **13** | yes | the URI above, no quotes; percent-encode special password characters |
| `DATABASE_URL_DIRECT` | `backend\.env` | **15** | yes for migrations | the same URI |

- **Free tier:** Supabase Free plan, 2 active projects; a project pauses after about 7 days without use.
- **Verify:** `pnpm check:config` shows `DATABASE_URL ok Supabase session pooler (IPv4, port 5432)`. Then, only when you decide to migrate (§5), `uv run alembic current` connects without error.

### 3.2 Groq: **Live AI, recommended first**
1. Website: <https://console.groq.com/>. Sign up or log in.
2. Open **API Keys**: <https://console.groq.com/keys> → **Create API Key** → name it `margdarshak-local` → submit → copy the key (starts with `gsk_`). Store it now; it is shown once.

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `GROQ_API_KEY` | `backend\.env` | **50** | Live AI only | no quotes |

- **Free tier:** Groq has a Free plan with per-organization limits; see **Settings → Limits** (<https://console.groq.com/settings/limits>). The published table lists e.g. `openai/gpt-oss-120b` (the app's default) at 10 requests/min and 100/day, though the page doesn't make clear which plan the table shows. The app caps each provider at `DEV_LLM_DAILY_CAP` (line 60, default 100/day). Whether the free plan needs a card is not stated on Groq's docs.
- **Verify:** check:config shows `GROQ_API_KEY ok` (a `WARN` about the format means a partial copy). The real test spends 1–2 free calls: §4.

### 3.3 Cloudflare Workers AI: **Live AI, recommended second (also powers semantic policy search)**
1. Website: <https://dash.cloudflare.com/>. Sign up (Free plan).
2. Left menu **AI** → **Workers AI** → **Use REST API**.
3. **Create a Workers AI API Token** → review the prefilled permissions → **Create API Token** → **Copy API Token**.
4. On the same page, under **Get Account ID**, copy the **Account ID** (32 characters, 0–9 and a–f).
   (A manual alternative is **My Profile → API Tokens → Create Token** with *Workers AI – Read* and *Workers AI – Edit*.)

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `CLOUDFLARE_ACCOUNT_ID` | `backend\.env` | **52** | Live AI (needs both) | 32 hex characters |
| `CLOUDFLARE_API_TOKEN` | `backend\.env` | **53** | Live AI (needs both) | no quotes |

- **Free tier:** "10,000 Neurons per day at no charge", resetting at 00:00 UTC. Above that, calls fail on the Free plan; there is no automatic charge.
- **Verify:** check:config (an ERROR if only one of the two is set). Then §4.

### 3.4 Gemini API: **optional**
1. Website: <https://aistudio.google.com/>. Sign in with **one** Google account; the free one is enough.
2. Open <https://aistudio.google.com/apikey> → **Create API key**. AI Studio creates or uses a Google Cloud project; every key belongs to a project. Copy the key (starts with `AIza`).

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `GEMINI_API_KEY` | `backend\.env` | **54** | optional | no quotes |

- **Free tier:** Flash models such as Gemini 3.6 Flash (the app's default) are "Free of charge" on the free tier. Limits are **per project**; current numbers are in AI Studio. Google states that free-tier content is "used to improve our products", so the app never sends anything you type to Gemini. **Don't** create keys in several accounts to multiply quota. Your Pro/Plus subscriptions don't change API limits.
- **Verify:** check:config, then §4.

### 3.5 OpenRouter: **optional last fallback**
1. Website: <https://openrouter.ai/>. Sign in.
2. **Settings → Privacy**: do not allow training/data collection.
3. **Keys** <https://openrouter.ai/settings/keys> → **Create Key** → name `margdarshak` → create → copy (starts with `sk-or-`).

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `OPENROUTER_API_KEY` | `backend\.env` | **55** | optional | no quotes |

- **Free tier:** models ending in `:free` allow 20 requests/min and 50/day (no purchase needed). Free models can disappear at any time.
- **Verify:** check:config, then §4. If §4 fails for OpenRouter, leave it off; the other providers cover every task.

### 3.6 SerpApi: **Live flight search (and warming demo flight prices)**
1. Website: <https://serpapi.com/>. Register (Free plan).
2. Signed in, open <https://serpapi.com/manage-api-key> and copy your private API key. The public pages don't describe this screen, so the label is unverified.

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `SERPAPI_API_KEY` | `backend\.env` | **40** | Live flights | no quotes |

- **Free tier:** "250 searches/mo", 50 per hour; only successful searches count. The app caps itself below that (200/month, 40/hour).
- **Verify:** `uv run python scripts/warm_flight_cache.py --dry-run` (makes no calls). Without `--dry-run` it spends about 15 searches; only run that when you choose.

### 3.7 Ignav: **Live flight search**
1. Website: <https://ignav.com/signup> ("Get API key"). Sign up with email.
2. After sign-up, open the dashboard (<https://ignav.com/dashboard>) and copy your API key. Ignav's docs don't name the exact page, so look for "API key" in the dashboard.

| Variable | File | Line | Required? | Format |
|---|---|---|---|---|
| `IGNAV_API_KEY` | `backend\.env` | **39** | Live flights | no quotes (sent as `X-Api-Key`) |

- **Free tier:** "1,000 free requests", **once per account, not monthly**, "No credit card". After that it is paid, so the app caps usage: `IGNAV_DEV_CAP` (line 42, 50 locally), plus lifetime 900 and 30/day by default. Don't raise these caps.
- **Verify:** check:config; then, with the backend running, <http://localhost:8000/api/v1/readyz> shows `"ignav": "configured"` (the key is never shown).

### 3.8 Supabase anonymous sign-in: **optional**
`docs/SETUP_SUPABASE.md` §5–6.

| Variable | File | Line | Value |
|---|---|---|---|
| `SUPABASE_URL` | `backend\.env` | **31** | Project Settings → API → Project URL (`https://<ref>.supabase.co`) |
| `NEXT_PUBLIC_SUPABASE_URL` | `frontend\.env.local` | **11** | the same URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | `frontend\.env.local` | **12** | Project Settings → API Keys → **Publishable** key (`sb_publishable_…`), or the legacy `anon` key. **Never** the secret/service_role key |

- **Verify:** check:config (ERROR if the URLs differ, or if a secret key appears in the frontend).

### 3.9 Test database: **integration tests only**
Second project `margdarshak-test`, the same steps as 3.1 → its Session pooler URI → `TEST_DATABASE_URL` (`backend\.env` line **17**). It must differ from `DATABASE_URL`; the checker refuses identical values, because tests create and drop schemas.

### 3.10 Production only
| Variable | Where | Value |
|---|---|---|
| `SESSION_TOKEN_PEPPER`, `IP_HASH_SALT` | `backend\.env` lines **26, 27** (optional locally); Render generates them | `python -c "import secrets;print(secrets.token_urlsafe(32))"`, run twice |
| `CORS_ORIGINS` | line **21**; Render | your Vercel URL, no trailing slash |
| `CORS_ORIGIN_REGEX` | line **23**; Render | optional, for Vercel preview URLs |
| `NEXT_PUBLIC_API_BASE_URL` | `frontend\.env.local` line **8** (localhost default is fine); Vercel | your Render URL |

See `docs/DEPLOYMENT_ENV_SETUP.md`.

---

## 4. Test AI keys for real (spends a few free calls, only when you choose)
```
cd /d C:\MargDarshak\backend
set "PATH=%APPDATA%\Python\Python314\Scripts;%PATH%"
uv run python scripts/verify_llm_providers.py
```
It sends one fixed synthetic prompt per configured provider plus one embedding (no user data), and prints `[ok]` or the
error type per provider, never the key.

## 5. Commands (CMD), in order

```
cd /d C:\MargDarshak
set "PATH=%APPDATA%\Python\Python314\Scripts;%PATH%"

:: once: dependencies
cd backend && uv sync && cd ..
cd frontend && pnpm install && cd ..

:: check configuration (safe, offline)
cd frontend && pnpm check:config && cd ..

:: database: ONLY after DATABASE_URL is set and you have decided to write to your Supabase project
cd backend
uv run alembic upgrade head
uv run python scripts/load_locations.py
uv run python scripts/load_heritage.py
uv run python scripts/load_trains.py
uv run python scripts/build_transfer_times.py
uv run python scripts/seed_demo.py
uv run python scripts/ingest_policies.py
cd ..

:: run (two separate CMD windows)
cd /d C:\MargDarshak\backend && uv run uvicorn app.main:app --reload
cd /d C:\MargDarshak\frontend && pnpm dev
:: open http://localhost:3000   (API health: http://localhost:8000/api/v1/readyz)

:: tests
cd /d C:\MargDarshak\backend && uv run pytest tests/unit -q
cd /d C:\MargDarshak\backend && uv run pytest tests/integration tests/api -q   (needs TEST_DATABASE_URL)
cd /d C:\MargDarshak\frontend && pnpm typecheck && pnpm lint && pnpm test:unit
cd /d C:\MargDarshak\frontend && pnpm build && pnpm exec playwright test
```
`load_trains.py` needs the raw timetable in `backend/data/raw/` (see `docs/DATA_SOURCES.md`). All loaders are idempotent, so re-running them is safe.

## 6. Configuration checklist

| Step | Provider | Credential | File path | Exact line | Required? | Verification |
|---|---|---|---|---|---|---|
| 1 | Supabase `margdarshak` | Session pooler URI | `backend\.env` | 13 `DATABASE_URL` | **Yes**: first launch | check:config `ok … session pooler` |
| 2 | Supabase `margdarshak` | same URI | `backend\.env` | 15 `DATABASE_URL_DIRECT` | **Yes**: migrations | `uv run alembic current` connects |
| 3 | Groq | API key | `backend\.env` | 50 `GROQ_API_KEY` | Live AI | check:config; §4 `[ok] groq` |
| 4 | Cloudflare | Account ID | `backend\.env` | 52 `CLOUDFLARE_ACCOUNT_ID` | Live AI (pair) | check:config |
| 5 | Cloudflare | Workers AI token | `backend\.env` | 53 `CLOUDFLARE_API_TOKEN` | Live AI (pair) | §4 `[ok] cloudflare` + embedding |
| 6 | Google AI Studio | Gemini key | `backend\.env` | 54 `GEMINI_API_KEY` | Optional | §4 `[ok] gemini` |
| 7 | OpenRouter | API key | `backend\.env` | 55 `OPENROUTER_API_KEY` | Optional | §4 `[ok] openrouter` |
| 8 | SerpApi | private key | `backend\.env` | 40 `SERPAPI_API_KEY` | Live flights | `warm_flight_cache.py --dry-run` |
| 9 | Ignav | API key | `backend\.env` | 39 `IGNAV_API_KEY` | Live flights | `/api/v1/readyz` → `ignav: configured` |
| 10 | Supabase | Project URL | `backend\.env` | 31 `SUPABASE_URL` | Optional (auth) | check:config |
| 11 | Supabase | Project URL | `frontend\.env.local` | 11 `NEXT_PUBLIC_SUPABASE_URL` | Optional (auth) | check:config: URLs match |
| 12 | Supabase | Publishable key | `frontend\.env.local` | 12 `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Optional (auth) | check:config: `public … key` |
| 13 | Supabase `margdarshak-test` | Session pooler URI | `backend\.env` | 17 `TEST_DATABASE_URL` | Integration tests | `pytest tests/api` runs, not skipped |
| 14 | (local) | 2 random strings | `backend\.env` | 26, 27 | Production (Render auto) | check:config `--target production` |
| 15 | Vercel URL | origin | `backend\.env` / Render | 21 `CORS_ORIGINS` | Production | no CORS errors in browser |
| 16 | Render URL | API base | Vercel / `frontend\.env.local` | 8 `NEXT_PUBLIC_API_BASE_URL` | Production | site loads past "waking up" |

Why these providers and how fallbacks work: `docs/LLM_PROVIDER_STRATEGY.md`. Deployment: `docs/DEPLOYMENT_ENV_SETUP.md`.
