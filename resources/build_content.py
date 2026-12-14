"""Build resources/content/*.json from resources/quotes.txt (D-017). Every line is copied verbatim.

Metadata is assigned from meaning: quotes take category/mood from their source section (A–J) and themes from
explicit words in the line; mascot dialogues take their context from the per-line map below (hand-assigned by
reading each line). Booking-outcome contexts are only given to lines that talk about that outcome.
Usage: python resources/build_content.py   (stdlib only; re-run after editing quotes.txt)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "quotes.txt"
OUT = HERE / "content"

ANIMATIONS = {"idle", "wave", "think", "excited", "celebrate", "sleep", "concerned", "fly"}
CONTEXTS = {
    "welcome", "home", "destination_selected", "journey_planning", "route_research", "route_comparison",
    "risky_connection", "no_results", "route_selected", "booking_progress", "booking_success", "booking_failure",
    "recovery", "journey_confirmed", "journey_completed",
}

# ---- travel quotes: section → (category, mood, contexts) ----
SECTIONS = {
    "A": ("wanderlust", "adventurous", ["welcome", "home", "journey_planning"]),
    "B": ("the_journey", "reflective", ["home", "route_research", "route_comparison", "route_selected"]),
    "C": ("nature", "serene", ["home", "destination_selected", "journey_planning"]),
    "D": ("india_culture", "curious", ["home", "destination_selected", "journey_planning"]),
    "E": ("togetherness", "warm", ["journey_planning", "route_selected", "journey_confirmed"]),
    "F": ("solo_travel", "empowering", ["journey_planning", "route_selected", "journey_confirmed"]),
    "G": ("spontaneity", "playful", ["journey_planning", "route_comparison", "recovery"]),
    "H": ("food_local_life", "cheerful", ["destination_selected", "journey_confirmed"]),
    "I": ("dreams_beginnings", "hopeful", ["welcome", "home", "journey_confirmed", "journey_completed"]),
    "J": ("short_punchy", "energetic", ["welcome", "home", "route_selected", "journey_confirmed"]),
}
# Themes only from explicit words, so a destination theme is never guessed from vague lines.
THEME_WORDS = {
    "mountains": r"\b(mountains?|pahad\w*|climbs?|clouds)\b",
    "coast": r"\b(ocean|beach(es)?|coastal|sea)\b",
    "rail": r"\b(train|railway|stations?)\b",
    "food": r"\b(food|snacks?|chai|tea|caf[eé]s?|meal|breakfasts?|flavours?|bite|aroma|momos)\b",
    "heritage": r"\b(history|monuments?|landmarks?|old streets)\b",
}
SECTION_THEME = {"E": "group", "F": "solo"}

# ---- mascot dialogues: id → contexts (from reading each line) ----
D = "destination_selected"
RAHII = {
    1: [D], 2: ["welcome"], 3: ["welcome", "home"], 4: ["journey_planning"], 5: [D], 6: [D], 7: ["home"],
    8: ["journey_confirmed"], 9: ["welcome"], 10: ["route_comparison"], 11: ["journey_planning"], 12: [D],
    13: ["welcome", "home"], 14: ["route_selected"], 15: ["journey_planning"], 16: ["home"], 17: [D], 18: ["home"],
    19: ["journey_confirmed"], 20: ["welcome"], 21: ["route_comparison"], 22: ["route_research"],
    23: ["route_comparison"], 24: ["route_research"], 25: ["route_research"], 26: ["route_research"],
    27: ["route_comparison"], 28: ["journey_planning"], 29: ["route_comparison"], 30: ["route_comparison"],
    31: ["route_selected"], 32: ["route_selected"], 33: ["booking_failure", "recovery"], 34: ["risky_connection"],
    35: ["recovery"], 36: ["no_results", "recovery"], 37: ["recovery"], 38: ["no_results", "recovery"], 39: [D],
    40: ["booking_progress"], 41: ["journey_completed"], 42: ["route_comparison"], 43: ["booking_success", "journey_confirmed"],
    44: ["journey_confirmed"], 45: ["journey_confirmed"], 46: ["journey_completed"], 47: ["journey_completed"],
    48: ["journey_completed"], 49: ["journey_completed"], 50: ["journey_completed"],
}
PANDA = {
    1: [D], 2: ["journey_planning"], 3: ["welcome"], 4: [D], 5: ["welcome"], 6: ["welcome"], 7: ["journey_planning"],
    8: ["home"], 9: ["journey_planning"], 10: [D], 11: [D], 12: ["route_selected"], 13: ["journey_planning"],
    14: ["route_selected"], 15: ["route_comparison"], 16: ["journey_planning"], 17: ["welcome"], 18: [D],
    19: ["journey_planning"], 20: ["home"], 21: ["route_comparison"], 22: ["route_research"], 23: ["route_comparison"],
    24: ["route_comparison"], 25: ["route_comparison"], 26: ["route_selected"], 27: ["route_comparison"],
    28: ["route_comparison"], 29: ["route_comparison"], 30: ["route_selected"], 31: ["booking_failure"],
    32: ["booking_failure", "recovery"], 33: ["recovery"], 34: ["recovery"], 35: ["booking_failure", "recovery"],
    36: ["recovery"], 37: ["risky_connection"], 38: ["recovery", "no_results"], 39: ["booking_progress"],
    40: ["journey_confirmed"], 41: ["booking_success", "journey_confirmed"], 42: ["booking_success", "journey_confirmed"],
    43: ["journey_confirmed"], 44: ["journey_confirmed"], 45: ["journey_confirmed"], 46: [D], 47: ["journey_completed"],
    48: ["journey_completed"], 49: ["journey_completed"], 50: ["journey_completed"],
}
CAT = {
    1: [D], 2: ["journey_planning"], 3: ["welcome"], 4: [D], 5: ["journey_planning"], 6: ["route_comparison"], 7: [D],
    8: [D], 9: ["journey_planning"], 10: ["welcome"], 11: ["route_research"], 12: [D], 13: [D], 14: ["home"],
    15: ["route_comparison"], 16: [D], 17: ["home"], 18: ["journey_planning"], 19: ["home"], 20: ["welcome"],
    21: ["route_comparison"], 22: ["risky_connection"], 23: ["route_comparison"], 24: ["route_comparison"],
    25: ["route_comparison"], 26: ["route_comparison"], 27: ["route_comparison"], 28: ["route_comparison"],
    29: ["route_comparison"], 30: ["route_selected"], 31: ["booking_failure", "recovery"], 32: ["recovery"],
    33: ["risky_connection"], 34: ["risky_connection"], 35: ["booking_failure", "recovery"],
    36: ["recovery", "no_results"], 37: ["recovery", "no_results"], 38: ["risky_connection"], 39: ["route_selected"],
    40: [D], 41: ["journey_confirmed"], 42: ["journey_confirmed"], 43: ["journey_confirmed"], 44: ["journey_confirmed"],
    45: ["home"], 46: ["welcome"], 47: ["journey_completed"], 48: ["journey_completed"], 49: ["journey_completed"],
    50: ["journey_completed"],
}
# Context → (mood, animation, expression, priority) defaults; per-line overrides below.
CONTEXT_STYLE = {
    "welcome": ("cheerful", "wave", "happy", 1),
    "home": ("cheerful", "idle", "happy", 1),
    D: ("excited", "excited", "delighted", 2),
    "journey_planning": ("curious", "idle", "curious", 1),
    "route_research": ("focused", "think", "thoughtful", 2),
    "route_comparison": ("thoughtful", "think", "thoughtful", 2),
    "risky_connection": ("cautious", "concerned", "concerned", 3),
    "no_results": ("calm", "concerned", "concerned", 3),
    "route_selected": ("encouraging", "excited", "happy", 2),
    "booking_progress": ("reassuring", "idle", "calm", 3),
    "booking_success": ("joyful", "celebrate", "delighted", 3),
    "booking_failure": ("calm", "concerned", "concerned", 3),
    "recovery": ("encouraging", "think", "calm", 3),
    "journey_confirmed": ("joyful", "celebrate", "delighted", 3),
    "journey_completed": ("nostalgic", "celebrate", "proud", 2),
}
ANIM_OVERRIDE = {
    ("rahii", 1): "fly", ("rahii", 7): "fly", ("rahii", 12): "fly", ("rahii", 31): "fly", ("rahii", 49): "fly",
    ("panda", 5): "sleep", ("panda", 20): "sleep", ("panda", 45): "sleep", ("panda", 22): "think",
    ("panda", 41): "celebrate", ("cat", 40): "excited",
}
HINGLISH = re.compile(
    r"\b(hai|hain|ho|kabhi|toh|mein|ka|ki|ke|nahi|chalo|bhi|bas|aur|dost|thoda|safar|chahiye|jaaye|jayega|jayegi|"
    r"wali|achha|zyada|kuch|iss|baar|mat|karna|raha|hoon|dekhte|dhoondh|rahe|bante|bhai|lete|phir|ek|din|ban|"
    r"apni|khud|waqt|sheher|galiyon|raste|doston|nayi|jagah|rukna|nikalte|kahaani|sunne|pahadon|saath)\b",
    re.I,
)


def lang(text: str) -> str:
    return "hinglish" if len(HINGLISH.findall(text)) >= 2 else "en"


def parse() -> dict[str, list[tuple[str | None, int, str]]]:
    parts: dict[str, list[tuple[str | None, int, str]]] = {"quotes": [], "rahii": [], "panda": [], "cat": []}
    part, section = "quotes", None
    for raw in SRC.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("Part 2"):
            part = "rahii"
        elif line.startswith("Part 3"):
            part = "panda"
        elif line.startswith("Part 4"):
            part = "cat"
        m = re.match(r"^([A-J])\. ", line)
        if part == "quotes" and m:
            section = m.group(1)
            continue
        m = re.match(r"^(\d+)\. (.+)$", line)
        if m:
            parts[part].append((section, int(m.group(1)), m.group(2)))
    return parts


def build() -> dict[str, list[dict]]:
    p = parse()
    quotes = []
    for section, n, text in p["quotes"]:
        cat, mood, ctx = SECTIONS[section]
        themes = sorted({t for t, rx in THEME_WORDS.items() if re.search(rx, text, re.I)} | (
            {SECTION_THEME[section]} if section in SECTION_THEME else set()))
        quotes.append({
            "id": f"TQ{n:03d}", "text": text, "language": lang(text), "category": cat, "mood": mood,
            "contexts": ctx, "themes": themes, "attribution": "original_margdarshak", "enabled": True,
        })
    out = {"travel_quotes": quotes}
    for key, mascot, prefix, cmap in (("rahii", "rahii", "RH", RAHII), ("panda", "panda", "PD", PANDA),
                                       ("cat", "explorer_cat", "CAT", CAT)):
        items = []
        for _, n, text in p[key]:
            ctx = cmap[n]
            mood, anim, expr, prio = CONTEXT_STYLE[ctx[0]]
            anim = ANIM_OVERRIDE.get((key, n), anim)
            themes = sorted(t for t, rx in THEME_WORDS.items() if re.search(rx, text, re.I))
            items.append({
                "id": f"{prefix}{n:03d}", "text": text, "language": lang(text), "category": ctx[0], "mood": mood,
                "contexts": ctx, "themes": themes, "attribution": "original_margdarshak", "enabled": True,
                "mascot": mascot, "animation": anim, "expression": expr, "priority": prio,
            })
        out[mascot] = items
    return out


def main() -> None:
    data = build()
    counts = {k: len(v) for k, v in data.items()}
    expected = {"travel_quotes": 200, "rahii": 50, "panda": 50, "explorer_cat": 50}
    if counts != expected:
        sys.exit(f"unexpected counts {counts}")
    for items in data.values():
        for it in items:
            assert set(it["contexts"]) <= CONTEXTS, it
            assert it.get("animation", "idle") in ANIMATIONS, it
    (OUT / "mascot_dialogues").mkdir(parents=True, exist_ok=True)
    dump = lambda path, obj: path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # noqa: E731
    dump(OUT / "travel_quotes.json", data["travel_quotes"])
    for m in ("rahii", "panda", "explorer_cat"):
        dump(OUT / "mascot_dialogues" / f"{m}.json", data[m])
    print(counts, "hinglish:", sum(1 for v in data.values() for i in v if i["language"] == "hinglish"))


if __name__ == "__main__":
    main()
