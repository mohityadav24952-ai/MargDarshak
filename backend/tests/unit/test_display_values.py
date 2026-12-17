"""Display values shared by API, calendar and LLM facts: place names and whole-rupee rounding (D-030)."""

from __future__ import annotations

from app.domain.money import whole_rupees
from app.services.search_service import humanize_place_ids, place_label

NAMES = {"city:bengaluru": "Bengaluru", "city:shimla": "Shimla"}


def test_place_label_uses_reference_names_and_never_shows_raw_ids():
    assert place_label(NAMES, "city:bengaluru") == "Bengaluru"
    assert place_label(NAMES, "city:new-delhi") == "New Delhi"  # not in the cache: tidy the id
    assert place_label({}, None) == "?"


def test_stored_titles_with_raw_ids_are_humanised():
    assert humanize_place_ids("city:bengaluru → city:shimla", NAMES) == "Bengaluru → Shimla"
    assert humanize_place_ids("Bengaluru → Shimla", NAMES) == "Bengaluru → Shimla"


def test_whole_rupees_matches_the_ui_rounding():
    # the UI shows Math.round(minor / 100); the summary used floor and said 1326 next to a 1,327 card
    assert whole_rupees(132697) == 1327
    assert whole_rupees(132650) == 1327
    assert whole_rupees(132649) == 1326
    assert whole_rupees(0) == 0


def test_llm_summary_markdown_is_flattened_to_plain_text():
    from app.services.search_service import plain_text

    md = (
        "- **Recommended**: 1 transfer, ₹1,327–₹2,096, risky.  \n"
        "3. **Cheapest**: ₹1,323\n"
        "* `Comfort` is slower"
    )
    out = plain_text(md)
    assert "**" not in out and "`" not in out and "\n" not in out
    assert not out.startswith(("-", "3."))
    assert out == "Recommended: 1 transfer, ₹1,327–₹2,096, risky. Cheapest: ₹1,323. Comfort is slower"
    assert plain_text("Option 3 is the fastest at 2.5 h.") == "Option 3 is the fastest at 2.5 h."
