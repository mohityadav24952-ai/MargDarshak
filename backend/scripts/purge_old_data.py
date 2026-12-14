"""Apply the §7.4 retention rules now (also run lazily once per IST day by the API).

Usage: uv run python scripts/purge_old_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import run_async  # noqa: E402


async def main() -> None:
    from app.db import init_engine
    from app.services.retention import purge

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    for name, n in (await purge()).items():
        print(f"{name}: {n}")


if __name__ == "__main__":
    run_async(main())
