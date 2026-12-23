"""Extract the reference data the tests use from the gitignored raw downloads into tests/fixtures/reference/.

Usage: uv run python scripts/build_test_reference.py
Keeps every row load_locations.build_rows() uses (all stations with a code and coordinates, all Indian airports
with scheduled service) and only the fields it reads, so tests see the same rows as a full load.
Sources: Datameet railways (CC0, 2016 snapshot) and OurAirports (public domain); see docs/DATA_SOURCES.md.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "tests" / "fixtures" / "reference"
AIRPORT_FIELDS = [
    "type",
    "name",
    "latitude_deg",
    "longitude_deg",
    "iso_country",
    "municipality",
    "scheduled_service",
    "iata_code",
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    features = json.loads((RAW / "stations.json").read_text(encoding="utf-8"))["features"]
    lines = [
        json.dumps(
            {
                "properties": {k: f["properties"].get(k) for k in ("code", "name", "state")},
                "geometry": {"coordinates": f["geometry"]["coordinates"]},
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for f in features
        if f.get("geometry") and f["properties"].get("code")
    ]
    (OUT / "stations.json").write_text(
        '{"features":[\n' + ",\n".join(lines) + "\n]}\n", encoding="utf-8", newline="\n"
    )

    with open(RAW / "airports.csv", encoding="utf-8") as f:
        airports = [
            r
            for r in csv.DictReader(f)
            if r["iso_country"] == "IN" and r["iata_code"] and r["scheduled_service"] == "yes"
        ]
    with open(OUT / "airports.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, AIRPORT_FIELDS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(airports)
    print(f"stations: {len(lines)}, airports: {len(airports)}")


if __name__ == "__main__":
    main()
