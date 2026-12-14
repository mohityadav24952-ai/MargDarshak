"""Safe configuration check: reads backend/.env (+ process env) and frontend/.env.local, validates
presence and shape, and prints a readiness report. It never prints a value, never calls a provider and never
spends quota. Exit code 1 when something blocks the chosen target.

Usage:
  uv run python scripts/check_config.py                 # local development
  uv run python scripts/check_config.py --target production
  (from frontend/: pnpm check:config)

To actually test keys (spends one tiny free-tier call per provider): uv run python scripts/verify_llm_providers.py
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import dotenv_values  # noqa: E402

from app.config_check import ERROR, INFO, OK, WARN, run_checks  # noqa: E402

REPO = ROOT.parent
BACKEND_ENV = ROOT / ".env"
FRONTEND_ENV = REPO / "frontend" / ".env.local"
BACKEND_KEYS = set(dotenv_values(ROOT / ".env.example")) if (ROOT / ".env.example").exists() else set()
MARK = {OK: "  ok ", WARN: " WARN", ERROR: "ERROR", INFO: "  -  "}


def _git_safety() -> list[tuple[str, str]]:
    """.env files must be ignored and untracked."""
    out = []
    for f in (BACKEND_ENV, FRONTEND_ENV):
        rel = f.relative_to(REPO).as_posix()
        try:
            ignored = (
                subprocess.run(["git", "check-ignore", "-q", rel], cwd=REPO, capture_output=True).returncode
                == 0
            )
            tracked = bool(
                subprocess.run(
                    ["git", "ls-files", rel], cwd=REPO, capture_output=True, text=True
                ).stdout.strip()
            )
        except OSError:
            return [(WARN, "git not found: could not confirm .env files are ignored")]
        if tracked:
            out.append(
                (ERROR, f"{rel} is committed to git: remove it (git rm --cached) and rotate every key in it")
            )
        elif not ignored:
            out.append((ERROR, f"{rel} is not git-ignored: add it to .gitignore"))
    return out or [(OK, ".env files are git-ignored and untracked")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--target", choices=("local", "production"), default="local")
    args = ap.parse_args()

    backend = dict(dotenv_values(BACKEND_ENV)) if BACKEND_ENV.exists() else {}
    # Process env wins (Render/CI set variables there); only names this app knows, never printed.
    for k in BACKEND_KEYS | set(backend):
        if os.environ.get(k):
            backend[k] = os.environ[k]
    frontend = dict(dotenv_values(FRONTEND_ENV)) if FRONTEND_ENV.exists() else {}

    print(f"MargDarshak configuration check: target={args.target}  (values are never shown)\n")
    print(
        f"backend/.env         {'found' if BACKEND_ENV.exists() else 'MISSING: copy backend/.env.example to backend/.env'}"
    )
    print(
        f"frontend/.env.local  {'found' if FRONTEND_ENV.exists() else 'not found (optional locally: defaults apply)'}\n"
    )

    report = run_checks(backend, frontend, args.target)
    for level, msg in _git_safety():
        report.add(level, "git", msg)

    width = max(len(f.var) for f in report.findings)
    for f in sorted(report.findings, key=lambda f: [ERROR, WARN, OK, INFO].index(f.level)):
        print(f"[{MARK[f.level]}] {f.var.ljust(width)}  {f.message}")
    print("\nReadiness")
    for k, v in report.readiness.items():
        print(f"  {k.ljust(30)} {v}")
    n_err, n_warn = len(report.errors), sum(f.level == WARN for f in report.findings)
    print(
        f"\n{n_err} error(s), {n_warn} warning(s). "
        + ("Ready." if report.ok else "Fix the errors above, then run this again.")
    )
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
