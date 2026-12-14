"""Build data/seeds/heritage_sites.json: prominent ASI monuments + Wikimedia Commons photo attribution.

Pipeline (offline, one-off; re-run to refresh):
  1. Read the ASI rows of the Hugging Face dataset nullpointer1/india-public-cultural-heritage
     (data/raw/heritage/heritage_sites.parquet; Bhuvan ASI Monuments, NDSAP licence).
  2. Read Wikidata items that carry an ASI monument ID (P1371): label, coordinates, sitelink count,
     image (P18), Commons category (P373), UNESCO designation (P1435 = Q9259). CC0.
  3. Match dataset rows to Wikidata items by distance + name similarity (one-to-one).
  4. Rank by prominence (sitelinks, UNESCO, has image) and keep the top --limit.
  5. Fetch Commons imageinfo/extmetadata for each P18 file: author, licence, licence URL, size.
     Images without a free licence or without an author are dropped, never guessed.
  6. Write the seed JSON consumed by scripts/load_heritage.py.

Usage (pyarrow is only needed here, not by the app):
  uv run --with pyarrow python scripts/build_heritage_seed.py [--limit 2000] [--extra 150] [--refresh]
Raw inputs and API caches live in the gitignored data/raw/heritage/.
"""

from __future__ import annotations

import csv
import html
import json
import math
import re
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "heritage"
SEEDS = ROOT / "data" / "seeds"
OUT = SEEDS / "heritage_sites.json"
HF_URL = (
    "https://huggingface.co/datasets/nullpointer1/india-public-cultural-heritage/"
    "resolve/main/data/heritage_sites.parquet"
)
WDQS = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
UA = "MargDarshak/0.1 (portfolio travel planner; offline one-off heritage import)"
CITY_RADIUS_KM = 60
HERO_MIN_WIDTH = 1600
HERO_MIN_RATIO = 1.25
DEFAULT_LIMIT = 2000
DEFAULT_EXTRA_IMAGE_SITES = 150  # top-ranked sites that get extra photos from their Commons category
MAX_IMAGES_PER_SITE = 4
NOT_A_PHOTO = re.compile(
    r"(map|plan|inscription|signboard|sign board|notice|board|drawing|sketch|diagram|logo|stamp|coin|ticket|"
    r"selfie|interior of a|asi plaque)",
    re.I,
)
IMAGEINFO_PARAMS = {
    "prop": "imageinfo",
    "iiprop": "url|size|mime|extmetadata",
    "iiurlwidth": "1920",
    "iiextmetadatafilter": "Artist|Credit|LicenseShortName|LicenseUrl|AttributionRequired|NonFree",
}

WD_QUERY = """SELECT ?item ?asi ?label ?coord ?img ?links ?commonscat WHERE {
  ?item wdt:P1371 ?asi ; wikibase:sitelinks ?links .
  OPTIONAL { ?item wdt:P625 ?coord } OPTIONAL { ?item wdt:P18 ?img }
  OPTIONAL { ?item wdt:P373 ?commonscat }
  OPTIONAL { ?item rdfs:label ?label . FILTER(LANG(?label)="en") } }"""
WD_UNESCO = "SELECT DISTINCT ?item WHERE { ?item wdt:P1371 ?asi ; wdt:P1435 wd:Q9259 . }"

STATE_FIX = {
    "chhatisgarh": "Chhattisgarh",
    "daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadar & nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "jammu & kashmir": "Jammu and Kashmir",
}
# Order matters: the first keyword found in the name wins.
CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("Tomb", ("taj mahal",)),
    ("Fort", ("fort", "qila", "kila", "durg", "citadel", "garh ")),
    ("Palace", ("palace", "mahal", "haveli")),
    ("Stepwell", ("stepwell", "step well", "baoli", "baori", "bawdi", "vav", "baradari")),
    ("Cave", ("cave", "rock cut", "rock-cut", "gumpha", "lena")),
    ("Stupa", ("stupa", "chaitya", "vihara", "monastery", "gompa")),
    ("Temple", ("temple", "mandir", "devalaya", "koil", "kovil", "shrine", "math ", "deul")),
    ("Mosque", ("mosque", "masjid", "idgah", "dargah")),
    ("Church", ("church", "cathedral", "chapel", "convent", "basilica")),
    ("Tomb", ("tomb", "maqbara", "gumbad", "gumbaz", "mausoleum", "rauza", "cemetery", "chhatri")),
    ("Gateway", ("gate", "darwaza", "darwaja", "pol ")),
    ("Minar & Pillar", ("minar", "pillar", "column", "stambha", "lat ")),
    ("Archaeological Site", ("mound", "excavat", "remains", "ruins", "site", "megalith")),
    ("Inscription", ("inscription", "edict", "rock edict")),
    ("Tank & Ghat", ("tank", "ghat", "kund", "pond", "lake")),
]
STOPWORDS = {"of", "the", "at", "and", "near", "a", "in", "on", "no", "known", "as", "called", "with", "sri"}
FREE_LICENSE = re.compile(
    r"^(cc0|cc[- ]by|public domain|pd|gfdl|fal|free art|godl|ogdl|attribution|no restrictions|copyrighted free use)",
    re.I,
)
GENERIC_NAME_TOKENS = {
    "fort",
    "temple",
    "temples",
    "mosque",
    "masjid",
    "tomb",
    "tombs",
    "baori",
    "caves",
    "cave",
    "palace",
    "whole",
    "ancient",
    "group",
    "monuments",
    "ruins",
    "remains",
    "including",
    "stupa",
    "site",
}


# ---------- pure helpers (unit-tested) ----------
def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def tokens(s: str | None) -> set[str]:
    return {t for t in re.findall(r"[a-z]+", (s or "").lower()) if t not in STOPWORDS and len(t) > 1}


def name_similarity(a: str | None, b: str | None) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def is_generic(name: str | None) -> bool:
    t = tokens(name)
    return bool(t) and t <= GENERIC_NAME_TOKENS


def accept_match(similarity: float, distance_km: float, dataset_name: str | None = None) -> bool:
    """Shared name token nearby, or a generic dataset name ("FORT") at the same coordinates."""
    if similarity > 0:
        return distance_km <= 0.25 or (similarity >= 0.5 and distance_km <= 2)
    return distance_km <= 0.005 and is_generic(dataset_name)


def first_shared_position(dataset_name: str | None, label: str | None) -> int:
    """Index of the first dataset-name word that also appears in the label (lower = more central)."""
    lt = tokens(label)
    words = [w for w in re.findall(r"[a-z]+", (dataset_name or "").lower()) if w not in STOPWORDS]
    return next((i for i, w in enumerate(words) if w in lt), 99)


def clean_text(s: str | None) -> str:
    s = (s or "").replace("�", "'")
    return re.sub(r"\s+", " ", s).strip()


def normalize_state(s: str | None) -> str | None:
    s = clean_text(s)
    if not s:
        return None
    return STATE_FIX.get(s.lower(), s if not s.isupper() else s.title())


def categorize(*names: str | None) -> str:
    text = " " + " ".join(clean_text(n).lower() for n in names if n) + " "
    for cat, kws in CATEGORY_KEYWORDS:
        if any(k in text for k in kws):
            return cat
    return "Monument"


def strip_html(s: str | None) -> str:
    return clean_text(html.unescape(re.sub(r"<[^>]+>", " ", s or "")))


def prominence(sitelinks: int, unesco: bool, has_image: bool) -> int:
    return sitelinks + (100 if unesco else 0) + (3 if has_image else 0)


def image_record(info: dict, file_title: str) -> dict | None:
    """Commons imageinfo -> attribution record, or None when the licence/author is not usable."""
    meta = {k: v.get("value") for k, v in (info.get("extmetadata") or {}).items()}
    license_name = strip_html(meta.get("LicenseShortName"))
    author = strip_html(meta.get("Artist")) or strip_html(meta.get("Credit"))
    if str(meta.get("NonFree", "")).lower() in ("true", "1") or not FREE_LICENSE.match(license_name):
        return None
    if not author:
        return None
    mime = info.get("mime", "")
    if not mime.startswith("image/") or mime == "image/svg+xml":
        return None
    w, h = int(info.get("width") or 0), int(info.get("height") or 0)
    thumb = info.get("thumburl") or info.get("url")
    preview = thumb.replace("/1920px-", "/500px-") if "/1920px-" in (thumb or "") else thumb
    return {
        "file_title": file_title,
        "image_url": info.get("url"),
        "thumbnail_url": thumb,
        "preview_url": preview,
        "source_page": info.get("descriptionurl"),
        "author": author[:300],
        "credit": strip_html(meta.get("Credit"))[:300] or None,
        "license": license_name,
        "license_url": meta.get("LicenseUrl") or None,
        "attribution_required": str(meta.get("AttributionRequired", "true")).lower() != "false",
        "width": w,
        "height": h,
        "mime": mime,
        "hero_suitable": w >= HERO_MIN_WIDTH and h > 0 and w / h >= HERO_MIN_RATIO,
        "source": "Wikimedia Commons",
        "verified": True,  # imageinfo returned the file with a free licence and an author
    }


def attribution_line(img: dict) -> str:
    return f"Photo: {img['author']} · Wikimedia Commons · {img['license']}"


# ---------- I/O ----------
def _get_json(client, url: str, params: dict, accept: str = "application/json") -> dict:
    for attempt in range(6):
        r = client.get(url, params=params, headers={"Accept": accept})
        if r.status_code in (429, 502, 503, 504):
            retry_after = r.headers.get("Retry-After", "")
            time.sleep(int(retry_after) if retry_after.isdigit() else 15 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise SystemExit(f"{url} kept failing ({r.status_code})")


def fetch_inputs(client, refresh: bool) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    pq_path = RAW / "heritage_sites.parquet"
    if refresh or not pq_path.exists():
        r = client.get(HF_URL, follow_redirects=True)
        r.raise_for_status()
        pq_path.write_bytes(r.content)
    wd_path = RAW / "wikidata_asi.json"
    if refresh or not wd_path.exists():
        data = _get_json(client, WDQS, {"query": WD_QUERY}, "application/sparql-results+json")
        wd_path.write_text(json.dumps(data), encoding="utf-8")
    un_path = RAW / "wikidata_unesco.json"
    if refresh or not un_path.exists():
        data = _get_json(client, WDQS, {"query": WD_UNESCO}, "application/sparql-results+json")
        un_path.write_text(json.dumps(data), encoding="utf-8")


def load_dataset() -> list[dict]:
    import pyarrow.parquet as pq  # noqa: PLC0415 — build-time only dependency

    table = pq.read_table(RAW / "heritage_sites.parquet").drop(["geometry"])
    seen: set[str] = set()
    out = []
    for r in table.to_pylist():  # the source repeats some rows verbatim; keep the first
        uid = r["entity_uid"]
        if (
            uid.startswith("asi:")
            and uid not in seen
            and clean_text(r["site_name"])
            and r["latitude"] is not None
        ):
            seen.add(uid)
            out.append(r)
    return out


def load_wikidata() -> dict[str, dict]:
    unesco = {
        b["item"]["value"].rsplit("/", 1)[1]
        for b in json.loads((RAW / "wikidata_unesco.json").read_text(encoding="utf-8"))["results"]["bindings"]
    }
    items: dict[str, dict] = {}
    rows = json.loads((RAW / "wikidata_asi.json").read_text(encoding="utf-8"))["results"]["bindings"]
    for b in rows:
        q = b["item"]["value"].rsplit("/", 1)[1]
        it = items.setdefault(
            q,
            {
                "qid": q,
                "asi_ids": set(),
                "label": None,
                "coord": None,
                "images": [],
                "commons_category": None,
                "sitelinks": int(b["links"]["value"]),
                "unesco": q in unesco,
            },
        )
        it["asi_ids"].add(b["asi"]["value"])
        if "label" in b:
            it["label"] = b["label"]["value"]
        if "commonscat" in b:
            it["commons_category"] = b["commonscat"]["value"]
        if "coord" in b and not it["coord"]:
            m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", b["coord"]["value"])
            if m:
                it["coord"] = (float(m[2]), float(m[1]))
        if "img" in b:
            title = "File:" + unquote(b["img"]["value"].rsplit("/", 1)[1])
            if title not in it["images"]:
                it["images"].append(title)
    return items


def match(rows: list[dict], items: dict[str, dict]) -> dict[str, tuple[dict, float, float]]:
    grid: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for it in items.values():
        if it["coord"]:
            grid[(round(it["coord"][0] * 20), round(it["coord"][1] * 20))].append(it)
    cands = []
    for r in rows:
        p = (r["latitude"], r["longitude"])
        g = (round(p[0] * 20), round(p[1] * 20))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for it in grid[(g[0] + dx, g[1] + dy)]:
                    d = haversine(p, it["coord"])
                    s = name_similarity(r["site_name"], it["label"])
                    if accept_match(s, d, r["site_name"]):
                        pos = first_shared_position(r["site_name"], it["label"])
                        cands.append((s, -pos, -d, r["entity_uid"], it["qid"]))
    cands.sort(reverse=True)
    used_rows: set[str] = set()
    used_items: set[str] = set()
    out = {}
    for s, _npos, nd, uid, q in cands:
        if uid in used_rows or q in used_items:
            continue
        used_rows.add(uid)
        used_items.add(q)
        out[uid] = (items[q], s, -nd)
    return out


def fetch_imageinfo(client, titles: list[str]) -> dict[str, dict]:
    cache_path = RAW / "commons_imageinfo.json"
    cache: dict[str, dict] = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    todo = [t for t in titles if t not in cache]
    for i in range(0, len(todo), 50):
        batch = todo[i : i + 50]
        data = _get_json(
            client,
            COMMONS_API,
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                **IMAGEINFO_PARAMS,
                "titles": "|".join(batch),
                "maxlag": "5",
            },
        )
        norm = {n["to"]: n["from"] for n in data.get("query", {}).get("normalized", [])}
        for page in data.get("query", {}).get("pages", []):
            title = norm.get(page["title"], page["title"])
            cache[title] = (page.get("imageinfo") or [{}])[0] if not page.get("missing") else {}
        for t in batch:
            cache.setdefault(t, {})
        cache_path.write_text(json.dumps(cache), encoding="utf-8")
        print(f"  commons imageinfo {min(i + 50, len(todo))}/{len(todo)}")
        time.sleep(3)
    return cache


def fetch_category_images(client, categories: list[str]) -> dict[str, dict[str, dict]]:
    """One categorymembers+imageinfo request per Commons category (cached): {category: {title: info}}."""
    cache_path = RAW / "commons_categories.json"
    cache: dict[str, dict[str, dict]] = (
        json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    )
    todo = [c for c in dict.fromkeys(categories) if c not in cache]
    for n, cat in enumerate(todo, start=1):
        data = _get_json(
            client,
            COMMONS_API,
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "generator": "categorymembers",
                "gcmtitle": f"Category:{cat}",
                "gcmtype": "file",
                "gcmlimit": "40",
                **IMAGEINFO_PARAMS,
                "maxlag": "5",
            },
        )
        cache[cat] = {
            pg["title"]: pg["imageinfo"][0]
            for pg in data.get("query", {}).get("pages", [])
            if pg.get("imageinfo")
        }
        if n % 10 == 0 or n == len(todo):
            cache_path.write_text(json.dumps(cache), encoding="utf-8")
            print(f"  commons categories {n}/{len(todo)}")
        time.sleep(3)
    return cache


def pick_extra_images(candidates: dict[str, dict], have: set[str], k: int) -> list[dict]:
    """Best extra photos: free licence + author, landscape hero size, not a map/plan/sign, largest first."""
    recs = []
    for title, info in candidates.items():
        if title in have or NOT_A_PHOTO.search(title) or info.get("mime") != "image/jpeg":
            continue
        rec = image_record(info, title)
        if rec and rec["hero_suitable"] and rec["width"] / max(rec["height"], 1) <= 2.6:
            rec["role"] = "commons_category"
            recs.append(rec)
    recs.sort(key=lambda r: (-min(r["width"], 6000), r["file_title"]))
    return recs[:k]


def read_cities() -> list[dict]:
    with open(SEEDS / "cities.csv", encoding="utf-8") as f:
        return [{"id": c["id"], "pt": (float(c["lat"]), float(c["lon"]))} for c in csv.DictReader(f)]


def build(limit: int, refresh: bool, extra_sites: int = DEFAULT_EXTRA_IMAGE_SITES) -> dict:
    import httpx

    with httpx.Client(headers={"User-Agent": UA}, timeout=90) as client:
        fetch_inputs(client, refresh)
        rows = load_dataset()
        items = load_wikidata()
        matched = match(rows, items)
        ranked = sorted(
            ((r, *matched[r["entity_uid"]]) for r in rows if r["entity_uid"] in matched),
            key=lambda t: (-prominence(t[1]["sitelinks"], t[1]["unesco"], bool(t[1]["images"])), t[3]),
        )[:limit]
        titles = [t for _, it, _, _ in ranked for t in it["images"]]
        info = fetch_imageinfo(client, titles)
        cats = [it["commons_category"] for _, it, _, _ in ranked[:extra_sites] if it["commons_category"]]
        cat_images = fetch_category_images(client, cats)

    cities = read_cities()
    sites, dropped_images, missing_images = [], [], 0
    for rank, (r, it, sim, dist) in enumerate(ranked, start=1):
        p = (r["latitude"], r["longitude"])
        city = min(cities, key=lambda c: haversine(p, c["pt"]))
        city_km = haversine(p, city["pt"])
        images = []
        for t in it["images"]:
            rec = image_record(info.get(t) or {}, t)
            if rec:
                rec["role"] = "wikidata_main"
                images.append(rec)
            else:
                dropped_images.append(t)
        if rank <= extra_sites and it["commons_category"]:
            have = {i["file_title"] for i in images}
            images += pick_extra_images(
                cat_images.get(it["commons_category"], {}), have, MAX_IMAGES_PER_SITE - len(images)
            )
        images.sort(key=image_order)
        missing_images += not images
        asi_name = clean_text(r["site_name"])
        name = clean_text(it["label"]) or asi_name
        sites.append(
            {
                "id": r["entity_uid"],
                "name": name,
                "asi_name": asi_name,
                "location": clean_text(r["location"]) or None,
                "district": clean_text(r["district"]) or None,
                "state": normalize_state(r["state"]),
                "asi_circle": clean_text(r["asi_circle"]) or None,
                "lat": round(r["latitude"], 6),
                "lon": round(r["longitude"], 6),
                "city_id": city["id"] if city_km <= CITY_RADIUS_KM else None,
                "city_distance_km": round(city_km, 1) if city_km <= CITY_RADIUS_KM else None,
                "category": categorize(name, asi_name),
                "wikidata_id": it["qid"],
                "asi_monument_id": sorted(it["asi_ids"])[0],
                "commons_category": it["commons_category"],
                "is_unesco": it["unesco"],
                "sitelinks": it["sitelinks"],
                "prominence_rank": rank,
                "match": {"name_similarity": round(sim, 2), "distance_m": round(dist * 1000)},
                "images": images,
            }
        )
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "provenance": "STATIC",
        "sources": {
            "sites": "Bhuvan ASI Monuments via Hugging Face nullpointer1/india-public-cultural-heritage "
            "(NDSAP, https://data.gov.in/terms-and-conditions)",
            "enrichment": "Wikidata (CC0): label, sitelinks, P18 image, P373, P1435",
            "images": "Wikimedia Commons; per-image author and licence below",
        },
        "stats": {
            "dataset_asi_rows": len(rows),
            "wikidata_items": len(items),
            "matched": len(matched),
            "selected": len(sites),
            "with_image": sum(1 for s in sites if s["images"]),
            "hero_suitable": sum(1 for s in sites if any(i["hero_suitable"] for i in s["images"])),
            "without_image": missing_images,
            "images_total": sum(len(s["images"]) for s in sites),
            "sites_with_2plus_images": sum(1 for s in sites if len(s["images"]) >= 2),
            "images_dropped_licence_or_author": len(dropped_images),
            "unesco": sum(1 for s in sites if s["is_unesco"]),
        },
        "dropped_images": dropped_images,
        "sites": sites,
    }


def image_order(i: dict) -> tuple:
    """Hero-suitable first; within that, Wikidata's curated main image (P18) before category photos."""
    return (not i["hero_suitable"], i.get("role") != "wikidata_main", -i["width"])


def reorder_existing(doc: dict, p18_by_qid: dict[str, list[str]]) -> int:
    """Tag roles and re-sort images of an existing seed in place (keeps analysis results). Returns sites changed."""
    changed = 0
    for s in doc["sites"]:
        main = set(p18_by_qid.get(s["wikidata_id"], []))
        before = [i["file_title"] for i in s["images"]]
        for i in s["images"]:
            i["role"] = "wikidata_main" if i["file_title"] in main else "commons_category"
        s["images"].sort(key=image_order)
        changed += before != [i["file_title"] for i in s["images"]]
    return changed


def main(argv: list[str]) -> None:
    if "--reorder-only" in argv:
        doc = json.loads(OUT.read_text(encoding="utf-8"))
        n = reorder_existing(doc, {q: it["images"] for q, it in load_wikidata().items()})
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"roles tagged; image order changed for {n} sites; wrote {OUT.relative_to(ROOT)}")
        return
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else DEFAULT_LIMIT
    extra = int(argv[argv.index("--extra") + 1]) if "--extra" in argv else DEFAULT_EXTRA_IMAGE_SITES
    doc = build(limit, refresh="--refresh" in argv, extra_sites=extra)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(doc["stats"], indent=1))
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
