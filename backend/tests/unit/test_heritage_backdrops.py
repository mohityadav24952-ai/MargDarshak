"""D-015 backdrop selection: destination-related only, rotation without immediate repetition."""

import csv
import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.services.heritage_service import SiteView, pick_backdrops, tier_for, usable_photos

SEEDS = Path(__file__).resolve().parents[2] / "data" / "seeds"


@lru_cache
def _sites() -> list[SiteView]:
    doc = json.loads((SEEDS / "heritage_sites.json").read_text(encoding="utf-8"))
    return [
        SiteView(
            id=s["id"],
            name=s["name"],
            category=s["category"],
            district=s["district"],
            state=s["state"],
            lat=s["lat"],
            lon=s["lon"],
            is_unesco=s["is_unesco"],
            prominence_rank=s["prominence_rank"],
            images=s["images"],
            location=s["location"],
        )
        for s in doc["sites"]
    ]


@lru_cache
def _cities() -> dict[str, dict]:
    with open(SEEDS / "cities.csv", encoding="utf-8") as f:
        return {c["id"]: c for c in csv.DictReader(f)}


def _pt(city_id: str) -> tuple[float, float]:
    c = _cities()[city_id]
    return float(c["lat"]), float(c["lon"])


def _pick(city_id: str, origin: str | None = None, **kw):
    c = _cities()[city_id]
    return pick_backdrops(_sites(), _pt(city_id), c["state"], origin=_pt(origin) if origin else None, **kw)


def _site(id_: str, lat: float, lon: float, state: str, photos: int = 1, rank: int = 1) -> SiteView:
    imgs = [
        {
            "file_title": f"File:{id_}-{i}.jpg",
            "image_url": "https://upload.wikimedia.org/o.jpg",
            "thumbnail_url": "https://upload.wikimedia.org/t.jpg",
            "preview_url": "https://upload.wikimedia.org/p.jpg",
            "source_page": "https://commons.wikimedia.org/wiki/File:X.jpg",
            "author": "A",
            "license": "CC BY-SA 4.0",
            "width": 3000,
            "height": 2000,
            "hero_suitable": True,
            "verified": True,
        }
        for i in range(photos)
    ]
    return SiteView(id_, id_, "Fort", None, state, lat, lon, False, rank, imgs)


def test_tiers():
    dest, origin = (26.91, 75.79), (28.61, 77.21)  # Jaipur, Delhi
    path = [origin, dest]
    assert tier_for((26.92, 75.82), "Rajasthan", dest, "Rajasthan", origin, path)[0] == "city"
    assert tier_for((27.6, 76.6), "Rajasthan", dest, "Rajasthan", origin, path)[0] == "nearby"
    assert tier_for((24.58, 73.71), "Rajasthan", dest, "Rajasthan", origin, path)[0] == "state"  # Udaipur
    assert tier_for((28.62, 77.22), "Delhi", dest, "Rajasthan", origin, path)[0] == "origin"
    assert tier_for((19.07, 72.88), "Maharashtra", dest, "Rajasthan", origin, path)[0] is None


def test_corridor_sites_qualify_only_near_the_path():
    origin, dest = (30.32, 78.03), (12.97, 77.59)  # Dehradun → Bengaluru
    on_path = (21.15, 77.8)  # close to the straight line
    off_path = (21.15, 85.0)
    assert tier_for(on_path, "Maharashtra", dest, "Karnataka", origin, [origin, dest])[0] == "corridor"
    assert tier_for(off_path, "Odisha", dest, "Karnataka", origin, [origin, dest])[0] is None


def test_unrelated_sites_are_never_returned():
    far = _site("far", 28.6, 77.2, "Delhi")  # Delhi monument, destination Goa
    assert pick_backdrops([far], (15.5, 73.8), "Goa") == []


def test_best_tier_wins_and_rotation_avoids_seen():
    sites = [_site(f"c{i}", 26.9, 75.8, "Rajasthan", photos=2, rank=i) for i in range(5)]
    sites.append(_site("state", 24.6, 73.7, "Rajasthan", rank=0))  # Udaipur: more prominent, but farther
    a = pick_backdrops(sites, (26.91, 75.79), "Rajasthan", limit=3)
    assert {b.tier for b in a} == {"city"}
    assert len({b.site_id for b in a}) == 3  # distinct sites first
    seen = frozenset(b.photo.file_title for b in a)
    b = pick_backdrops(sites, (26.91, 75.79), "Rajasthan", seen=seen, limit=3)
    assert not seen & {x.photo.file_title for x in b}
    firsts = {pick_backdrops(sites, (26.91, 75.79), "Rajasthan", variant=v)[0].site_id for v in range(12)}
    assert len(firsts) >= 3, "different sessions open on different monuments"


def test_cooldown_rotates_monuments_across_visits():
    sites = [_site(f"c{i}", 26.9, 75.8, "Rajasthan", photos=2, rank=i) for i in range(6)]
    history: list[str] = []
    shown = []
    for _visit in range(4):
        (b,) = pick_backdrops(
            sites, (26.91, 75.79), "Rajasthan", variant=7, seen_sites=tuple(history), limit=1
        )
        shown.append(b.site_id)
        history.insert(0, b.site_id)
    assert len(set(shown)) == 4, shown


def test_second_photo_of_a_site_after_alternatives():
    sites = [_site("only", 26.9, 75.8, "Rajasthan", photos=3)]
    a = pick_backdrops(sites, (26.91, 75.79), "Rajasthan", limit=3)
    assert len({b.photo.file_title for b in a}) == 3 and {b.site_id for b in a} == {"only"}


def test_rejected_quality_photos_are_never_used():
    s = _site("dark", 26.9, 75.8, "Rajasthan")
    s.images[0]["quality"] = {"usable": False}
    assert usable_photos(s.images) == []
    assert pick_backdrops([s], (26.91, 75.79), "Rajasthan") == []


def test_attribution_is_complete():
    (b,) = pick_backdrops([_site("x", 26.9, 75.8, "Rajasthan")], (26.9, 75.8), "Rajasthan", limit=1)
    assert b.photo.attribution == "Photo: A · Wikimedia Commons · CC BY-SA 4.0"
    assert b.provenance == "STATIC"


@pytest.mark.parametrize(
    ("city_id", "expect_state"),
    [
        ("city:agra", "Uttar Pradesh"),
        ("city:jaipur", "Rajasthan"),
        ("city:goa", "Goa"),
        ("city:bengaluru", "Karnataka"),
    ],
)
def test_real_seed_gives_destination_backdrops(city_id, expect_state):
    items = _pick(city_id)
    assert items, f"no backdrop for {city_id}"
    assert all(b.state == expect_state or b.tier != "state" for b in items)
    assert all(b.photo.author and b.photo.license for b in items)


def test_delhi_to_jaipur_is_dominated_by_jaipur():
    items = _pick("city:jaipur", origin="city:delhi", limit=3, variant=11)
    assert all(b.tier in ("city", "nearby") for b in items), [(b.site_name, b.tier) for b in items]


def test_mobile_and_caption_fields():
    (b,) = _pick("city:agra", limit=1, dest_name="Agra")
    assert "/960px-" in b.photo.mobile_url or b.photo.mobile_url == b.photo.image_url
    assert b.place == "Agra, Uttar Pradesh"
    assert 0 <= b.photo.focal_x <= 1


def test_agra_shows_agra_monuments():
    names = {b.site_name for b in _pick("city:agra", limit=5)}
    assert names & {"Taj Mahal", "Agra Fort", "Akbar's Tomb", "Tomb of I'timād-ud-Daulah", "Fatehpur Sikri"}


def test_destination_site_is_shown_first_when_one_is_drawn():
    from app.services.heritage_service import TIERS, pick_backdrops

    dest = (31.1048, 77.1734)  # Shimla
    city = _site("asi:city", 31.10, 77.17, "Himachal Pradesh")
    near = [_site(f"asi:near{i}", 29.97 - i * 0.01, 76.85, "Haryana") for i in range(5)]  # ~150 km away
    for v in range(20):
        out = pick_backdrops([city, *near], dest, None, variant=v)
        tiers = [b.tier for b in out]
        assert tiers == sorted(tiers, key=TIERS.index)
        if "city" in tiers:
            assert out[0].tier == "city"
