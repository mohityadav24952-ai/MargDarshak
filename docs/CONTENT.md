# Travel quotes and companion dialogue

Source: `resources/quotes.txt` (original MargDarshak writing). Structured by `resources/build_content.py` into:

| File | Entries | IDs | Hinglish |
|---|---|---|---|
| `resources/content/travel_quotes.json` | 200 | TQ001–TQ200 | 21 |
| `resources/content/mascot_dialogues/rahii.json` | 50 | RH001–RH050 | 4 |
| `resources/content/mascot_dialogues/panda.json` | 50 | PD001–PD050 | 4 |
| `resources/content/mascot_dialogues/explorer_cat.json` | 50 | CAT001–CAT050 | 1 |
| **Total** | **350** | | **30** |

Every line is kept exactly as written (a test compares it with the source, in order). Nothing was translated or
invented, and all entries carry `attribution: "original_margdarshak"`.
Fields: `id, text, language (en|hinglish), category, mood, contexts, attribution, enabled`, plus for dialogue
`mascot, animation, expression, priority`. Quote categories follow the source's ten sections (wanderlust, the
journey, nature, India and culture, togetherness, solo travel, spontaneity, food and local life, dreams and
beginnings, short and punchy; 20 each). Themes such as mountains, coast, solo and group come from the wording
of each line. Dialogue contexts were assigned per line from its meaning (`build_content.py` maps).

## Selection engine (`frontend/lib/content/selector.ts`, pure, tested)

- **Context** comes only from real app state (`contextFor`): welcome, home, destination_selected, route_research (run running), route_comparison / no_results (run finished), route_selected, risky_connection, booking_progress, booking_failure, journey_confirmed, journey_completed (journey status), and recovery (open recovery case).
- **Outcome contexts** (booking success/failure, confirmed, completed, recovery) never borrow lines from other contexts. A "confirmed" line therefore cannot appear before the journey is confirmed (test 12).
- **Themes:** scenery lines (mountains/coast) are eligible only when the destination is known to be one (`CITY_THEMES` in `lib/quotes.ts`, a short explicit list of cities); solo and group lines follow the real traveller count. Nothing is assumed when data is missing.
- **Language:** English by default; Hinglish lines are mixed in unless the preference is English-only.
- **No repetition:** the last 12 shown are skipped and earlier ones deprioritised (localStorage, 60 remembered). A per-session seed (sessionStorage) varies picks across sessions.
- **Fallback:** an empty everyday context borrows from a neighbouring one; if nothing fits, no line is shown.

## Where it appears

| Screen | Quote | Companion line |
|---|---|---|
| Home | "A thought for the road", under the planner: italic serif with a thin saffron rule, no card | Beside the companion in the hero: welcome or home, then destination_selected when a destination is picked |
| Plan (results) | Right column under the map, once the run completes (route_comparison / no_results) | Route header: route_research while searching, then comparison |
| Journey | – | journey status: route_selected / booking_progress / booking_failure / journey_confirmed / journey_completed |
| Recovery | – | recovery while open; silent once resolved |

**Restraint (per your advice):** no timer rotation. A quote changes only when its context or destination changes,
with a crossfade and no layout shift. A companion line appears only on a meaningful state change, stays 7 s,
then fades. Only the selected companion appears, one per screen. Lines announce through `aria-live="polite"`.

## Animations

Dialogue `animation` values map to rig states that exist (`ANIMATION_TO_STATE`): idle, wave, think,
excited→found, celebrate, sleep→resting, concerned, fly→celebrating (no flight cycle yet; see `MASCOT_ASSETS.md`).

## Tests

`cd frontend && pnpm test:unit` runs `tests/content.test.mts`, 10 tests covering the 12 requested checks: counts, sequential IDs, verbatim
source lines, no duplicates, schema/languages, mascot IDs, supported animations, context selection, repetition,
fallback, booking-state safety.
