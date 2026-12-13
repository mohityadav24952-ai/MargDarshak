# PROGRESS.md: resume checkpoint (2026-12-14, end of session 3)

Resume rule: read this file, then `FINAL_HANDOVER.md`, `CLAUDE.md`, `docs/DECISIONS.md` (D-010…D-014) and `USER_ACTION_CHECKLIST.md`.

Tooling:
- `uv` is at `%APPDATA%\Python\Python314\Scripts` (bash: `export PATH="$APPDATA/Python/Python314/Scripts:$PATH"`).
- pnpm 9 and Node 24 are installed.
- Playwright uses the installed Chrome (`channel: chrome`).

## Phase status
| Phase | Status |
|---|---|
| P0–P8 | Code complete, committed on `main` (not pushed) |
| P9 contingency | Not started: flexible dates, extra corridors, extra Rahii poses, Duffel sandbox |

## Verification
- **Backend:** 194 passed, 28 skipped (all DB/API tests skipped: no `TEST_DATABASE_URL`). ruff clean.
- **Frontend:** lint, typecheck and build clean. Playwright smoke 4/4 (mocked API).
- **Never run against Postgres:** repositories, Saga runner claim SQL, retention SQL, RAG SQL, demo scenarios.

## Exact next task
1. When the user has done checklist steps 1.1–1.2, run `uv run pytest tests/api -q`. Fix first-contact DB failures, phase by phase (p1 → p2 → p3 → p5).
2. Then run `uv run alembic upgrade head` and the loaders on the prod project; local manual test (checklist §6).
3. After deployment: production smoke (checklist §10), including the redeploy-mid-Saga check.
4. P9 items, in blueprint order, if time allows.

## Blockers (all on the user; see USER_ACTION_CHECKLIST.md)
- No Supabase projects.
- No provider or LLM keys.
- No GitHub remote.
- Not deployed to Render or Vercel.
