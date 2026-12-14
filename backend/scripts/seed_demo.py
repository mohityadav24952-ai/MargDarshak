"""Seed the providers mirror and demo_scenarios (§5.3, §11.5). Idempotent.

Usage: uv run python scripts/seed_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402


def scenario_rows() -> list[dict]:
    raw = yaml.safe_load((ROOT / "data" / "seeds" / "demo_scenarios.yaml").read_text(encoding="utf-8"))
    return [
        {
            "id": s["id"],
            "title": s["title"],
            "description": " ".join(s["description"].split()),
            "setup": s["setup"],
            "faults": s["faults"],
            "sort_order": s.get("sort_order", 0),
        }
        for s in raw["scenarios"]
    ]


async def main() -> None:
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import DemoScenario
    from app.providers.registry import sync_providers_mirror

    init_engine()
    await sync_providers_mirror()
    async with session_scope() as db:
        for row in scenario_rows():
            stmt = insert(DemoScenario).values(**row)
            await db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["id"], set_={k: stmt.excluded[k] for k in row if k != "id"}
                )
            )
    print(f"providers mirror synced; {len(scenario_rows())} demo scenarios upserted")


if __name__ == "__main__":
    run_async(main())
