# Monument data sources

The heritage visual library (`heritage_sites`, decision D-015) combines three public sources. Every record is reference data with provenance **STATIC**.

## 1. ASI monument list (base records)
- **What:** Hugging Face dataset `nullpointer1/india-public-cultural-heritage`, file `data/heritage_sites.parquet` (checked on 2026-12-14: the repo has `data/heritage_sites.parquet`, `db/heritage_sites.duckdb`, `sources.json`, `scripts/build.py`). We use the parquet. The DuckDB file holds the same table.
- **Upstream:** Bhuvan ASI Monuments + Survey of India Monuments, via `ramSeraph/indian_facilities` release `cultural`. Coordinates are bounding-box centroids.
- **Licence:** NDSAP / Government Open Data Licence – India (<https://data.gov.in/terms-and-conditions>): reuse with attribution.
- **Structure:** 6,879 rows with columns `entity_uid, site_name, description, location, state, district, asi_circle, protected_by, longitude, latitude, geometry (WKB), source`.
  - 4,283 rows are ASI (`entity_uid` = `asi:<CIRCLE><STATE><NO>[_sub]`, e.g. `asi:AGRUP028_13`).
  - 2,596 rows are Survey of India; they have blank names and are **not used**.
  - `description` repeats `site_name`. Some rows are exact duplicates, which the build drops.
  - State spellings are normalized (`Chhatisgarh` → `Chhattisgarh`, `DAMAN & DIU` → `Dadra and Nagar Haveli and Daman and Diu`).
- **Local copy:** `backend/data/raw/heritage/` (gitignored; the build script re-downloads it).
- **Not used:** the dataful.in list named in `prompts/UI/ui1.txt` §9. The Hugging Face dataset already covers the same ASI list with coordinates and circle, and it downloads without interaction.

## 2. Wikidata (prominence, names, photo links)
- **What:** SPARQL query (`query.wikidata.org`) for every item with an **ASI monument ID (P1371)**. It returns the English label, coordinates (P625), sitelink count, image (P18), Commons category (P373) and UNESCO World Heritage designation (P1435 = Q9259).
- **Licence:** CC0.
- **Why:** the ASI list has no popularity signal and often uses generic names ("FORT AS A WHOLE"). The Wikidata sitelink count (number of Wikipedia language editions) gives an objective prominence ranking, and the label gives the common name ("Kumbhalgarh").
- **Matching:** ASI rows and Wikidata items share upstream coordinates, but their ID numbering differs (`DHDKA289` vs `N-KA-D286`). Matching is therefore one-to-one, on distance plus name-token overlap:
  - a shared token within 250 m, or ≥50 % overlap within 2 km;
  - a generic ASI name ("FORT", "Baori") at the same point (≤5 m).
  - Ties prefer the row whose name *starts* with the shared word, so "Taj and grounds…" beats "Saheli Burj… of the Taj".

## 3. Wikimedia Commons (photographs + attribution)
- **What:** MediaWiki API `prop=imageinfo` with `extmetadata` (`Artist`, `Credit`, `LicenseShortName`, `LicenseUrl`, `AttributionRequired`, `NonFree`). It is called for each Wikidata P18 file and, for the 150 highest-ranked sites, for the files in the site's Commons category.
- **Kept per image:** file title, original URL, 1920 px thumbnail, 500 px preview, file page, author (HTML stripped), credit, licence, licence URL, attribution-required flag, width/height, MIME, `hero_suitable` (≥1600 px wide, landscape ≥1.25:1).
- **Rejected:** files with no author, a non-free licence or `NonFree=true`, SVG/non-images, and, for category extras, non-JPEG files or titles suggesting maps, plans, signs or drawings.
- **Accepted licences:** CC0, CC BY, CC BY-SA, Public Domain, GFDL, Free Art License, GODL-India.
- **Reuse rule:** <https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia/en>. The app must show `Photo: <author> · Wikimedia Commons · <licence>` with a link to the file page.
- **No binaries stored:** the repo and DB hold URLs and attribution only. Images load from `upload.wikimedia.org` at the requested thumbnail size.

## Request etiquette
Identifying User-Agent, sequential requests, 50 titles per imageinfo call, a 3 s pause between Commons calls, `maxlag=5`, and `Retry-After` honoured on 429. Every response is cached in `backend/data/raw/heritage/`, so re-runs only fetch what is missing.

## Pipeline
```
cd backend
uv run --with pyarrow python scripts/build_heritage_seed.py   # → data/seeds/heritage_sites.json (committed)
uv run alembic upgrade head                                    # creates heritage_sites (0002)
uv run python scripts/load_locations.py                        # cities first, for city links
uv run python scripts/load_heritage.py                         # idempotent upsert + verification counts
```

Image steps (quality analysis, curated-image ordering, manifest, E2E fixtures): `docs/MONUMENT_IMAGE_PROCESSING.md`.
Background selection rules: `docs/MONUMENT_BACKGROUND_SELECTION.md`. Counts: `docs/MONUMENT_ASSET_MANIFEST.md`.

## Known coverage gaps
- **State-protected monuments are absent.** The dataset is the ASI (central) list, so for example Jaipur's Hawa Mahal, Amber Fort and City Palace (state-protected) are not included. A seed record named "Hawa Mahal" is a different ASI structure in Udaipur district. Adding state lists needs a verified, licensed source (pending).
- 524 of the 2,000 selected sites have no photo (almost all have no Wikidata image at all; 1 image was dropped for missing licence/author). They never appear as backdrops.

## Map base (route map)
Natural Earth 1:10m Admin 0 countries, **India point-of-view** edition (public domain, <https://www.naturalearthdata.com/about/terms-of-use/>), simplified offline into `frontend/lib/map/indiaGeo.ts`. It is shown as a schematic base; stop coordinates come from the app's own `locations` table.
