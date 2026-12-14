"""Load Datameet railways (CC0, snapshot 2016-08-08) into trains + train_stops.

- running_days: not present in the dataset → NULL ("running days not verified", confidence 0.4, §4.10).
- Intermediate rows with arrival == departure are pass-through timing points, not halts → skipped (D-006).
- day_offset from the dataset's 1-based `day`; when missing, inferred from time rollover.
Usage: uv run python scripts/load_trains.py [--dry-run]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402

RAW = ROOT / "data" / "raw"
DATASET_VERSION = "datameet-railways@2016-08-08"
TIMETABLE_YEAR = 2016
CLASS_FLAGS = {
    "first_ac": "1A",
    "second_ac": "2A",
    "third_ac": "3A",
    "sleeper": "SL",
    "chair_car": "CC",
    "first_class": "FC",
}


def _t(v) -> time | None:
    if not v or v == "None":
        return None
    h, m, *s = (int(x) for x in v.split(":"))
    return time(h % 24, m)


def _mins(t: time | None) -> int | None:
    return None if t is None else t.hour * 60 + t.minute


def build_stops(rows: list[dict]) -> list[dict]:
    rows = sorted(rows, key=lambda r: r["id"])
    out: list[dict] = []
    day = 0
    last = None
    for i, r in enumerate(rows):
        arr, dep = _t(r["arrival"]), _t(r["departure"])
        terminal = i == 0 or i == len(rows) - 1
        cur = _mins(arr if arr is not None else dep)
        if r.get("day") is not None:
            day = int(r["day"]) - 1
        elif last is not None and cur is not None and cur < last:
            day += 1
        if cur is not None:
            last = _mins(dep) if dep is not None else cur
        if not terminal and arr is not None and dep is not None and arr == dep:
            continue
        out.append(
            {
                "station_code": r["station_code"],
                "arrival_time": None if i == 0 else arr,
                "departure_time": None if i == len(rows) - 1 else dep,
                "day_offset": day,
            }
        )
    return out


def build(known_stations: set[str] | None = None) -> tuple[list[dict], list[dict], dict]:
    trains = json.loads((RAW / "trains.json").read_text(encoding="utf-8"))["features"]
    sched = json.loads((RAW / "schedules.json").read_text(encoding="utf-8"))
    by_train = defaultdict(list)
    for r in sched:
        by_train[r["train_number"]].append(r)
    train_rows, stop_rows = [], []
    stats = {"trains": 0, "skipped_no_schedule": 0, "dropped_unknown_station": 0}
    for f in trains:
        p = f["properties"]
        num = p["number"]
        stops = build_stops(by_train.get(num, []))
        if known_stations is not None:
            before = len(stops)
            stops = [s for s in stops if s["station_code"] in known_stations]
            stats["dropped_unknown_station"] += before - len(stops)
        if len(stops) < 2:
            stats["skipped_no_schedule"] += 1
            continue
        classes = [c for k, c in CLASS_FLAGS.items() if p.get(k)]
        train_rows.append(
            {
                "number": num,
                "name": p["name"],
                "train_type": p.get("type"),
                "classes": classes,
                "running_days": None,
                "dataset_version": DATASET_VERSION,
                "timetable_year": TIMETABLE_YEAR,
            }
        )
        for seq, s in enumerate(stops, start=1):
            stop_rows.append(
                {
                    "train_number": num,
                    "seq": seq,
                    "station_id": f"stn:{s['station_code']}",
                    "arrival_time": s["arrival_time"],
                    "departure_time": s["departure_time"],
                    "day_offset": s["day_offset"],
                    "distance_km": None,
                }
            )
        stats["trains"] += 1
    return train_rows, stop_rows, stats


async def write(train_rows: list[dict], stop_rows: list[dict]) -> None:
    from sqlalchemy import delete, text
    from sqlalchemy.dialects.postgresql import insert

    from app.db import init_engine, session_scope
    from app.db_models import Train, TrainStop

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    async with session_scope() as db:
        await db.execute(delete(TrainStop))
        await db.execute(delete(Train))
        for i in range(0, len(train_rows), 2000):
            await db.execute(insert(Train).values(train_rows[i : i + 2000]))
        for i in range(0, len(stop_rows), 5000):
            await db.execute(insert(TrainStop).values(stop_rows[i : i + 5000]))
        n = (await db.execute(text("SELECT count(*) FROM train_stops"))).scalar_one()
    print(f"train_stops rows: {n}")


async def known_station_codes() -> set[str]:
    from sqlalchemy import text

    from app.db import init_engine, session_scope

    if init_engine() is None:
        raise SystemExit("DATABASE_URL is not set")
    async with session_scope() as db:
        rows = (
            (await db.execute(text("SELECT code FROM locations WHERE kind='rail_station'"))).scalars().all()
        )
    return set(rows)


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    known = None if dry else run_async(known_station_codes())
    t, s, stats = build(known)
    print(stats, "stops:", len(s))
    if not dry:
        run_async(write(t, s))
