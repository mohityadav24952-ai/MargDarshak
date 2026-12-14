# Monument background selection

Implemented in `backend/app/services/heritage_service.py` (`pick_backdrops`, `tier_for`). Pure function, unit-tested.
No landmark is hard-coded: every pick comes from the 2,000-site seed and its coordinates.

## Relevance tiers (strict priority)

| Tier | Rule | Caption eyebrow |
|---|---|---|
| `city` | within **60 km** of the destination city centre | A glimpse of your destination |
| `nearby` | within **200 km** of the destination | A glimpse of your destination |
| `corridor` | within **40 km** of the straight path origin → via stops → destination (point-to-segment distance), and not past the ends | Along your route |
| `origin` | within **60 km** of the origin | Where you set out from |
| `state` | same state as the destination (regional fallback) | From the region |

Anything else is **never** returned ("unrelated sites are never returned" test). The corridor uses the straight
path between stops, which approximates the region a journey passes through; it is not a claim about the actual track.

Caption place: the destination's name is used only when a `city`-tier site is **within 15 km**; otherwise the
site's own district from the ASI record (e.g. a temple 48 km from Bengaluru shows "Kolar, Karnataka").

## Weighted, diverse picking

1. Candidates are grouped by tier. The engine walks the tiers in order, collecting the **12 best fresh sites per tier**, until it has at least 4 fresh sites.
2. *Fresh* = not among the monuments shown in the recent cooldown (`seen_sites`, default cooldown 6 visits) and with a usable photo not in `seen`.
3. Weight per site = `prominence_weight × photo_quality`:
   - `prominence_weight = 1 / (1 + rank / 75)`. Famous sites are likelier, but rank 300 still has a fair chance, so the most famous monument is not chosen every time.
   - `photo_quality` comes from the image analysis: resolution, landscape ratio, sharpness, exposure. Photos marked unusable are excluded.
4. A seeded RNG (`variant | destination | history length`) draws sites without replacement. The result is deterministic for a session, different across sessions, and different on repeat visits.
5. For each chosen site, the best **unseen** photo is used. A second photo of the same monument is used only after the alternatives are exhausted.

## Examples (real output from the seed, via `scripts/export_backdrop_fixtures.py`)

- Dehradun → Bengaluru: Bhoga Nandeeshwara Temple (Kolar dist.), Tipu Sultan's Summer Palace, Bengaluru Fort.
- Dehradun → Agra: Chini Ka Rauza, Agra Fort, Tomb of Mariam-uz-Zamani. The Taj Mahal is in the pool and rotates in on other visits.
- Delhi → Jaipur: Sun Temple, Jama Masjid, a temple with fresco paintings, all in Jaipur district.
- Mumbai → Goa: Church of Our Lady of the Rosary, Basilica of Bom Jesus, Safa Masjid.

## Known limitations

- **Jaipur:** Hawa Mahal, Amber Fort and City Palace are **state-protected**, not ASI-protected, so they are not in the ASI dataset. Jaipur shows ASI-listed Jaipur monuments instead. (A "Hawa Mahal" record in the seed is a different structure in Udaipur district; it would never be captioned as Jaipur.) Adding state-protected monuments needs another verified source; this is recorded as pending.
- Cities with no ASI monument within 200 km that has a photo fall back to the state tier, then to the drawn landscape.
- Automated quality checks cannot judge whether a photo shows the **recognisable** view (see `MONUMENT_IMAGE_PROCESSING.md`, spot check).
