"""Destination-aware heritage backdrops (D-015, engine v2 — docs/DYNAMIC_BACKGROUND_ENGINE.md).

Relevance tiers (a site takes its best tier; unrelated sites are never returned):
  city      ≤ 60 km from the destination
  nearby    ≤ 200 km from the destination
  corridor  ≤ 40 km from the journey path (origin → via points → destination), away from both ends
  origin    ≤ 60 km from the origin
  state     same state as the destination
Tiers are added in that order until enough fresh sites exist, so the destination dominates whenever it can.
Within the pool a seeded weighted draw (relevance × photo quality × damped prominence × recency) picks distinct
sites; recently shown sites (cooldown) and photos are skipped while alternatives exist, and a site's other
photos are used only after other good sites. Deterministic for the same inputs (seed = variant + history).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound
from app.repositories import heritage as repo
from app.repositories import locations as loc_repo
from app.schemas.heritage import HeritageBackdrop, HeritageBackdropResponse, HeritagePhoto

CITY_KM = 60
NEARBY_KM = 200
CORRIDOR_KM = 40
ORIGIN_KM = 60
TIERS = ("city", "nearby", "corridor", "origin", "state")
TIER_WEIGHT = {"city": 1.0, "nearby": 0.55, "corridor": 0.4, "origin": 0.25, "state": 0.18}
MIN_FRESH_SITES = 4  # widen to the next tier until this many not-recently-shown sites exist
DEFAULT_COOLDOWN = 6  # sites shown in the last N backdrops are skipped while alternatives exist
POOL_PER_TIER = 12  # the best fresh sites per tier compete; minor sites don't dilute a famous destination


@dataclass(frozen=True)
class SiteView:
    id: str
    name: str
    category: str
    district: str | None
    state: str | None
    lat: float
    lon: float
    is_unesco: bool
    prominence_rank: int
    images: list[dict]
    location: str | None = None


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def segment_distance_km(
    p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> tuple[float, float]:
    """Distance from p to segment a–b (local equirectangular; fine at corridor scale) and position t ∈ [0,1]."""
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    ax, ay, bx, by, px, py = a[1] * k, a[0], b[1] * k, b[0], p[1] * k, p[0]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy) * 111.2, t


def _norm_state(s: str | None) -> str:
    return " ".join((s or "").lower().replace("&", "and").split())


def tier_for(
    site: tuple[float, float],
    site_state: str | None,
    dest: tuple[float, float],
    dest_state: str | None,
    origin: tuple[float, float] | None = None,
    path: list[tuple[float, float]] | None = None,
) -> tuple[str | None, float]:
    d = haversine_km(dest, site)
    if d <= CITY_KM:
        return "city", d
    if d <= NEARBY_KM:
        return "nearby", d
    if origin and path and len(path) >= 2:
        do = haversine_km(origin, site)
        if do > ORIGIN_KM:  # not just the origin city
            for a, b in zip(path, path[1:], strict=False):
                off, _ = segment_distance_km(site, a, b)
                if off <= CORRIDOR_KM:
                    return "corridor", d
    if origin and haversine_km(origin, site) <= ORIGIN_KM:
        return "origin", d
    if dest_state and _norm_state(site_state) == _norm_state(dest_state):
        return "state", d
    return None, d


def usable_photos(images: list[dict]) -> list[dict]:
    """Inspected, licensed, attributed photos; hero-quality first, smaller landscape ones only as a last resort."""
    ok = [
        i
        for i in images
        if i.get("verified")
        and i.get("author")
        and i.get("license")
        and (i.get("quality") or {}).get("usable", True)
    ]
    hero = [i for i in ok if i.get("hero_suitable")]
    return hero or [i for i in ok if i.get("width", 0) >= 1280 and i.get("width", 0) > i.get("height", 0)]


def photo_quality(p: dict) -> float:
    q = p.get("quality") or {}
    res = min(1.0, p.get("width", 0) / 3000) ** 0.5
    sharp = min(1.0, (q.get("sharpness") or 400) / 800) ** 0.5
    main = (
        1.25 if p.get("role") == "wikidata_main" else 1.0
    )  # Wikidata's curated image: usually the iconic view
    return main * (1.0 if p.get("hero_suitable") else 0.6) * (0.6 + 0.4 * res) * (0.7 + 0.3 * sharp)


def prominence_weight(rank: int) -> float:
    """Famous sites are favoured (rank 1 ≈ 1.0, rank 300 ≈ 0.2); the cooldown, not this weight, rotates them."""
    return 1 / (1 + rank / 75)


def pick_backdrops(
    sites: list[SiteView],
    dest: tuple[float, float],
    dest_state: str | None,
    *,
    origin: tuple[float, float] | None = None,
    via: list[tuple[float, float]] | None = None,
    variant: int = 0,
    seen: frozenset[str] = frozenset(),
    seen_sites: tuple[str, ...] = (),
    cooldown: int = DEFAULT_COOLDOWN,
    limit: int = 3,
    dest_name: str | None = None,
) -> list[HeritageBackdrop]:
    path = [origin, *(via or []), dest] if origin else None
    cool = set(seen_sites[:cooldown])
    older = set(seen_sites[cooldown:])
    by_tier: dict[str, list[tuple[SiteView, float, list[dict]]]] = {t: [] for t in TIERS}
    for s in sites:
        tier, d = tier_for((s.lat, s.lon), s.state, dest, dest_state, origin, path)
        photos = usable_photos(s.images)
        if tier and photos:
            by_tier[tier].append((s, d, photos))

    # Widen tier by tier until enough fresh sites; the destination dominates whenever it can.
    pool: list[tuple[str, SiteView, float, list[dict]]] = []
    for t in TIERS:
        ranked = sorted(by_tier[t], key=lambda x: x[0].prominence_rank)
        fresh_t = [
            x for x in ranked if x[0].id not in cool and any(p["file_title"] not in seen for p in x[2])
        ]
        keep = fresh_t[:POOL_PER_TIER] or ranked[:POOL_PER_TIER]
        pool += [(t, s, d, ph) for s, d, ph in keep]
        fresh = [x for x in pool if x[1].id not in cool and any(p["file_title"] not in seen for p in x[3])]
        if len(fresh) >= MIN_FRESH_SITES:
            break
    if not pool:
        return []
    fresh = [x for x in pool if x[1].id not in cool and any(p["file_title"] not in seen for p in x[3])]
    candidates = fresh or pool  # everything shown recently: allow repeats rather than an empty screen

    rng = random.Random(f"{variant}|{dest}|{len(seen_sites)}|{len(seen)}")

    def weight(x: tuple[str, SiteView, float, list[dict]]) -> float:
        t, s, _, photos = x
        best = max(photo_quality(p) for p in photos)
        recency = 0.5 if s.id in older else 1.0
        return TIER_WEIGHT[t] * best * prominence_weight(s.prominence_rank) * recency

    chosen: list[tuple[str, SiteView, float, dict]] = []
    remaining = list(candidates)
    while remaining and len(chosen) < limit:
        w = [weight(x) for x in remaining]
        idx = rng.choices(range(len(remaining)), weights=w, k=1)[0]
        t, s, d, photos = remaining.pop(idx)
        unseen = [p for p in photos if p["file_title"] not in seen] or photos
        chosen.append((t, s, d, max(unseen, key=photo_quality)))
    # Too few sites: use further unseen photos of the chosen sites.
    if len(chosen) < limit:
        used = {c[3]["file_title"] for c in chosen}
        for t, s, d, photos in candidates:
            for p in sorted(photos, key=photo_quality, reverse=True):
                if len(chosen) < limit and p["file_title"] not in used and p["file_title"] not in seen:
                    chosen.append((t, s, d, p))
                    used.add(p["file_title"])
    # The page shows the first item: a site in the destination itself always comes first when one was drawn,
    # so a 185 km "nearby" monument never stands in for the destination (D-030). Order within a tier is kept.
    chosen.sort(key=lambda c: TIERS.index(c[0]))
    return [_backdrop(t, s, d, p, dest_name) for t, s, d, p in chosen]


COMPASS = {
    "north",
    "south",
    "east",
    "west",
    "central",
    "north east",
    "north west",
    "south east",
    "south west",
}


def _place(s: SiteView, tier: str, dest_name: str | None, distance_km: float = 0.0) -> str:
    """Caption place: the destination's name for sites within 15 km of it, else the district (raw ASI location strings
    such as "Near X's tomb" are not used); always with the state."""

    def tidy(x: str | None) -> str | None:
        return x.title() if x and x.isupper() else x

    district = tidy(s.district)
    if district and district.lower() in COMPASS:
        district = None
    town = dest_name if tier == "city" and dest_name and distance_km <= 15 else district
    if town and s.state and town.lower() == s.state.lower():
        town = None
    return ", ".join(x for x in (town, s.state) if x)


def _sized(url: str, px: int) -> str:
    return url.replace("/1920px-", f"/{px}px-") if "/1920px-" in url else url


def _backdrop(tier: str, s: SiteView, d: float, p: dict, dest_name: str | None = None) -> HeritageBackdrop:
    q = p.get("quality") or {}
    focal = q.get("focal") or [0.5, 0.5]
    tone = q.get("tone") or {}
    image_url = p["thumbnail_url"] or p["image_url"]
    return HeritageBackdrop(
        site_id=s.id,
        site_name=s.name,
        category=s.category,
        district=s.district,
        state=s.state,
        place=_place(s, tier, dest_name, d),
        tier=tier,
        distance_km=round(d, 1),
        is_unesco=s.is_unesco,
        photo=HeritagePhoto(
            file_title=p["file_title"],
            image_url=image_url,
            mobile_url=_sized(image_url, 960),
            preview_url=p.get("preview_url") or image_url,
            source_page=p["source_page"],
            author=p["author"],
            license=p["license"],
            license_url=p.get("license_url"),
            attribution=f"Photo: {p['author']} · Wikimedia Commons · {p['license']}",
            width=p["width"],
            height=p["height"],
            focal_x=focal[0],
            focal_y=focal[1],
            tone_brightness=tone.get("brightness", 1.0),
            tone_contrast=tone.get("contrast", 1.0),
        ),
    )


async def _point(db: AsyncSession, location_id: str | None):
    if not location_id:
        return None
    loc = await loc_repo.get(db, location_id)
    if loc is None:
        return None
    city = await loc_repo.get(db, loc.city_id) if loc.city_id else None
    anchor = city or loc
    return anchor if anchor.lat is not None and anchor.lon is not None else None


async def backdrops(
    db: AsyncSession,
    destination_id: str,
    *,
    origin_id: str | None = None,
    via_ids: list[str] | None = None,
    variant: int = 0,
    seen: list[str] | None = None,
    seen_sites: list[str] | None = None,
    limit: int = 3,
) -> HeritageBackdropResponse:
    if await loc_repo.get(db, destination_id) is None:
        raise NotFound("Unknown destination.")
    dest = await _point(db, destination_id)
    if dest is None:
        return HeritageBackdropResponse(destination_id=destination_id, destination_name="", items=[])
    origin = await _point(db, origin_id)
    via = [v for v in [await _point(db, i) for i in (via_ids or [])] if v is not None]
    rows = await repo.candidates(
        db,
        [(p.lat, p.lon) for p in [dest, *([origin] if origin else []), *via]],
        dest.state,
    )
    sites = [
        SiteView(
            id=r.id,
            name=r.name,
            category=r.category,
            district=r.district,
            state=r.state,
            lat=r.lat,
            lon=r.lon,
            is_unesco=r.is_unesco,
            prominence_rank=r.prominence_rank,
            images=list(r.images or []),
            location=r.location,
        )
        for r in rows
    ]
    items = pick_backdrops(
        sites,
        (dest.lat, dest.lon),
        dest.state,
        origin=(origin.lat, origin.lon) if origin else None,
        via=[(v.lat, v.lon) for v in via],
        variant=variant,
        seen=frozenset(seen or []),
        seen_sites=tuple(seen_sites or []),
        limit=limit,
        dest_name=dest.name,
    )
    return HeritageBackdropResponse(destination_id=destination_id, destination_name=dest.name, items=items)
