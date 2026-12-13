"""§13.3 Location search (unit part): ranking over the real seed + Datameet + OurAirports rows."""

from __future__ import annotations

from difflib import SequenceMatcher

import pytest

from app.services.location_service import Candidate, rank
from tests.helpers import reference_rows


@pytest.fixture(scope="module")
def all_rows():
    import load_locations

    rows, _ = load_locations.build_rows()
    return rows


def _db_like_candidates(rows, q: str) -> list[Candidate]:
    """Mimics repositories.locations.candidates(): substring or trigram-ish similarity."""
    qn = q.lower()
    out = []
    for r in rows:
        st = r["search_text"]
        sim = max((SequenceMatcher(None, qn, w).ratio() for w in st.split()), default=0)
        if qn in st or sim > 0.6:
            out.append(
                Candidate(
                    r["id"],
                    r["kind"],
                    r["name"],
                    r["alt_names"],
                    r["code"],
                    r["city_id"],
                    r["state"],
                    r["popularity"],
                    sim,
                )
            )
    return out


def test_de_prefix_returns_delhi_dehradun_deoghar(all_rows):
    top = rank("De", _db_like_candidates(all_rows, "De"), 8)
    names = [c.name for c in top if c.kind == "city"]
    assert names[:3] == ["Delhi", "Dehradun", "Deoghar"]


def test_misspelling_banglore_resolves_bengaluru(all_rows):
    top = rank("Banglore", _db_like_candidates(all_rows, "Banglore"), 5)
    assert top[0].id == "city:bengaluru"


def test_same_name_cities_disambiguated_by_state(all_rows):
    top = rank("Aurangabad", _db_like_candidates(all_rows, "Aurangabad"), 8)
    cities = [c for c in top if c.kind == "city" and c.name == "Aurangabad"]
    assert {c.state for c in cities} == {"Maharashtra", "Bihar"}
    bil = [c for c in rank("Bilaspur", _db_like_candidates(all_rows, "Bilaspur"), 8) if c.kind == "city"]
    assert {c.state for c in bil} == {"Chhattisgarh", "Himachal Pradesh"}


def test_exact_code_ranks_first(all_rows):
    top = rank("DED", _db_like_candidates(all_rows, "DED"), 5)
    assert top[0].id == "apt:DED"


def test_reference_rows_have_city_members():
    rows = {r["id"]: r for r in reference_rows()}
    assert rows["stn:DDN"]["city_id"] == "city:dehradun"
    assert rows["apt:BLR"]["city_id"] == "city:bengaluru"
    assert rows["city:dehradun"]["has_airport"] and rows["city:dehradun"]["has_major_station"]
