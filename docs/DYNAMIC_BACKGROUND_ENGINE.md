# Dynamic heritage background engine

The destination-aware monument photograph behind the planner (home) and the route header (plan page).
Selection rules: `MONUMENT_BACKGROUND_SELECTION.md`. Image handling: `MONUMENT_IMAGE_PROCESSING.md`.
Data sources and licences: `MONUMENT_DATA_SOURCES.md`, `MONUMENT_ASSET_MANIFEST.md`.

## Flow

1. The user picks a destination (and maybe an origin) in the planner. **Only a change of destination or origin** triggers a new pick; date, traveller count, budget and comfort never do.
2. The frontend calls `GET /api/v1/heritage/backdrops?destination_id=&origin_id=&variant=&seen=&seen_sites=&limit=3` (`lib/api/hooks/heritage.ts`, cached for the session, no retries).
   - `variant`: a per-browser-session seed (sessionStorage), so different sessions get different picks.
   - `seen` / `seen_sites`: the last 20 photos and monuments shown (localStorage), so repeat visits rotate.
3. The backend (`services/heritage_service.py`) loads at most 600 candidate rows with one indexed query (destination box, path corridor, same state) and runs the deterministic weighted pick. It returns up to 3 items, each with monument name, category, district/state caption, relation tier, distance, provenance `STATIC` and one photo (desktop, mobile and preview URLs, author, licence, licence URL, source page, focal point, tone).
4. `components/heritage/HeritageBackdrop.tsx` shows the **first** item:
   - `<picture>`: a 960 px mobile source (`max-width: 767px`), a 1920 px desktop image and a 500 px preview; `object-position` from the image's focal point; mild CSS brightness/contrast from the analysis.
   - Crossfade on load (opacity transition; no layout shift, since the box is fixed-size). The next item is used **only if the image fails to load**; there is no timer rotation.
   - After load, the photo and monument are recorded as seen.
   - If no item or every image fails, a drawn SVG landscape (`Landscape.tsx`) is shown. It is never an unrelated monument.
5. Caption (editorial, top right on desktop; below the photo band on mobile): eyebrow by tier ("A glimpse of your destination" / "Along your route" / "Where you set out from" / "From the region"), monument name, "District, State · India", and a credit button "Photo: author · licence". The button opens a dialog with the photographer, source, linked licence, monument data source, relation to the trip, and the `STATIC` provenance badge.

## Performance

- Only one full-size image is downloaded per view. The other two items are metadata only, and their images load only if the first fails.
- Images come from Wikimedia's CDN (`upload.wikimedia.org` / `thumb.wikimedia.org`, allowed in the CSP), cached by the browser. No image collection is shipped to the client; the response is about 3 KB.
- Pure CSS transitions; no canvas or WebGL; no animation while idle.
- WebP/AVIF: Commons thumbnails are served as JPEG for JPEG originals. Serving WebP/AVIF needs self-hosted derivatives (a new storage service), which is pending your approval (rule 10). See `MONUMENT_IMAGE_PROCESSING.md`.

## Readability

A paper-coloured wash runs only on the left, where the heading and planner sit, plus a soft fade into the page at the bottom. A small radial shade sits only behind the caption. There is no full-image dark overlay, so the monument stays bright.

## Tests

- Backend `tests/unit/test_heritage_backdrops.py` (15): tier rules, corridor eligibility, "unrelated sites are never returned", best tier first, rotation over 12 variants, cooldown across 4 visits, second photo only after alternatives, rejected-quality photos never used, attribution fields, real-seed picks for Agra/Jaipur/Goa/Bengaluru, Delhi→Jaipur stays local, captions.
- Frontend E2E `e2e/showcase.spec.ts` (mocked API, real engine output from `scripts/export_backdrop_fixtures.py`): the backdrop renders for the chosen destination, the caption eyebrow, the credit dialog with Wikimedia Commons, desktop and mobile.
