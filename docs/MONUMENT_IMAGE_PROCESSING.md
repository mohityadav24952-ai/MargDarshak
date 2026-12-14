# Monument image processing

How heritage photos are chosen, checked and served. Originals are never modified or re-hosted.

## Pipeline

| Step | Script | What it does |
|---|---|---|
| 1. Candidates | `backend/scripts/build_heritage_seed.py` | For each of the 2,000 selected monuments: Wikidata's curated main image (P18), plus, for the 150 most prominent, up to 4 JPEG photos from the monument's Commons category. |
| 2. Licence and attribution gate | same | Commons `imageinfo`/`extmetadata`: author, licence short name, licence URL, size, MIME. **Dropped:** no author, non-free licence, non-image or SVG, and category files whose names indicate maps, plans, logos, coins, stamps or scans. Free licences accepted: CC0, CC BY, CC BY-SA, public domain, GFDL, FAL, GODL/OGDL. |
| 3. Hero suitability | same | `hero_suitable` = width ≥ 1600 px **and** landscape ratio ≥ 1.25 (category photos also ≤ 2.6, no panoramas). |
| 4. Order | same (`image_order`) | Hero-suitable first; within that, Wikidata's curated image (`role: wikidata_main`) before category photos (`role: commons_category`); then larger first. `--reorder-only` applies this to an existing seed without rebuilding. |
| 5. Visual analysis | `backend/scripts/analyze_heritage_images.py` (Pillow) | Downloads the 500 px Commons preview (cached in the git-ignored `data/raw/heritage/previews/`, 0.5 s between requests) and measures **brightness**, **contrast**, **sharpness** (variance of an edge filter) and an **edge-energy focal point** (clamped to 15–85% × 20–80%). Rejects images below sharpness 120, contrast 0.10 or outside brightness 0.16–0.86 (`usable: false`). Computes a mild tone correction: brightness ×0.94–1.08, contrast ×1.06 only for flat images. |
| 6. Manifest | `backend/scripts/export_heritage_manifest.py` | `data/seeds/heritage_image_manifest.csv`, one row per photo with attribution and analysis result, plus the counts. |

## Derivatives (desktop, mobile, thumbnail)

Commons generates resized derivatives of every file on request, so MargDarshak stores **URLs, not copies**:

| Use | URL | Notes |
|---|---|---|
| Desktop backdrop | `…/thumb/…/1920px-<file>` | `image_url` / `thumbnail_url` |
| Mobile backdrop | `…/thumb/…/960px-<file>` | served through `<picture media="(max-width: 767px)">`. The mobile layout shows the photo as its own 300 px band with a focal-point crop (`object-position`), not a shrunken desktop background. |
| Preview / analysis | `…/thumb/…/500px-<file>` | |
| Original | `upload.wikimedia.org/…/<file>` | linked from the credit dialog ("View original file") |

Cropping is done by `object-fit: cover` and the measured focal point; nothing is stretched. The tone correction is a CSS `filter` (brightness/contrast within ±8%); there is no saturation boost, HDR or sharpening. Orientation is whatever Commons renders, since Commons applies EXIF rotation to its thumbnails.

**WebP/AVIF:** Commons thumbnails of JPEG originals are JPEG. Producing WebP/AVIF needs self-hosted derivatives, which means a storage/CDN service (Supabase Storage or similar) and re-hosting CC BY-SA files with their licence notices. That is a new service and a repository-size cost, so it is **not done** and pending your decision (CLAUDE.md rule 10).

## What is and isn't verified

- **Licence and author:** verified for every stored photo (step 2). 1 image was dropped for missing licence/author.
- **Image quality:** measured automatically (step 5) for the photos analysed so far. See `MONUMENT_ASSET_MANIFEST.md` for the counts at the time of writing; rerun `export_heritage_manifest.py` for current numbers.
- **"Does the photo show this monument?":** every photo is either the monument's own Wikidata image or a file from the monument's own Commons category, so the subject association comes from the community's curation, not from a guess. A manual spot check of 4 random analysed photos (2026-12-14) found all 4 showed the right site: Modhera Sun Temple and Brahmeswara (Bhubaneswar) as strong views; Adhai Din Ka Jhonpra as an interior ceiling close-up; Jaisalmer Fort as a building inside the fort.
- **Not automated:** watermark detection and "is this the recognisable view?". Close-ups and interiors pass the numeric checks. The curated-image preference (step 4, plus a 1.25× weight in the selector) is the mitigation: for example, the Taj Mahal's own image now leads over category photos of its fountain and shoe rack. Pending: a manual review of the top ~150 destinations' first photo.

## Commands

```
cd backend
uv run --with pyarrow python scripts/build_heritage_seed.py          # rebuild from cached downloads (no network unless missing)
uv run --with pillow  python scripts/analyze_heritage_images.py       # resumable; previews cached
uv run --with pyarrow python scripts/build_heritage_seed.py --reorder-only   # tag roles, curated image first
uv run python scripts/export_heritage_manifest.py                     # manifest CSV + counts
uv run python scripts/export_backdrop_fixtures.py                     # E2E fixtures from the real engine
uv run python scripts/load_heritage.py                                # upsert into Supabase (when DB is configured)
```
