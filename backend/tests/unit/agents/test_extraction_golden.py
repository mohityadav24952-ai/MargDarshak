"""Golden extraction set (§13.3): English + Hinglish through the deterministic extractor (the LLM path is
validated into the same patch shape; the regex result also back-fills anything the model misses)."""

from datetime import date

import pytest

from app.agents import fallbacks

TODAY = date(2027, 1, 13)  # Wednesday
PLACES = {
    "delhi": "city:delhi",
    "dehradun": "city:dehradun",
    "mumbai": "city:mumbai",
    "bengaluru": "city:bengaluru",
    "bangalore": "city:bengaluru",
    "goa": "city:goa",
    "jaipur": "city:jaipur",
    "haridwar": "city:haridwar",
}


def lookup(n):
    return PLACES.get(n.strip().lower())


GOLDEN = [
    (
        "Mujhe kal Dehradun se Delhi jana hai",
        {"origin_id": "city:dehradun", "destination_id": "city:delhi", "depart_date": "2027-01-14"},
    ),
    (
        "parso delhi se jaipur, 2 log",
        {
            "origin_id": "city:delhi",
            "destination_id": "city:jaipur",
            "depart_date": "2027-01-15",
            "passengers": {"adults": 2, "children": 0},
        },
    ),
    (
        "agle shukravar bangalore to goa sirf bus",
        {
            "origin_id": "city:bengaluru",
            "destination_id": "city:goa",
            "depart_date": "2027-01-15",
            "modes": ["BUS"],
        },
    ),
    (
        "Delhi to Mumbai, 8k ke andar",
        {"origin_id": "city:delhi", "destination_id": "city:mumbai", "budget_max_minor": 800000},
    ),
    (
        "from Dehradun to Bengaluru on 25 jan, 2 adults 1 child, cheapest please",
        {
            "origin_id": "city:dehradun",
            "destination_id": "city:bengaluru",
            "depart_date": "2027-01-25",
            "passengers": {"adults": 2, "children": 1},
            "comfort": "budget",
        },
    ),
    (
        "tomorrow from haridwar to delhi under 2000",
        {
            "origin_id": "city:haridwar",
            "destination_id": "city:delhi",
            "depart_date": "2027-01-14",
            "budget_max_minor": 200000,
        },
    ),
    (
        "next monday jaipur to delhi only train",
        {
            "origin_id": "city:jaipur",
            "destination_id": "city:delhi",
            "depart_date": "2027-01-18",
            "modes": ["TRAIN"],
        },
    ),
]


@pytest.mark.parametrize("text,expected", GOLDEN)
def test_golden(text, expected):
    got = fallbacks.extract(text, TODAY, lookup)
    for k, v in expected.items():
        assert got.get(k) == v, (k, got)


@pytest.mark.parametrize(
    "text,intent",
    [
        ("3AC ticket 10 ghante pehle cancel karu to kitna refund?", "policy"),
        ("baggage allowance on IndiGo?", "policy"),
        ("why is option 2 slower?", "select"),
        ("hello", "smalltalk"),
        ("kal delhi se mumbai", "requirements"),
    ],
)
def test_intent_keywords(text, intent):
    assert fallbacks.classify_intent(text) == intent


def test_templates_use_only_system_facts():
    assert fallbacks.clarification(["depart_date"], []) == "Which date do you want to travel?"
    assert "past" in fallbacks.clarification([], ["DEPART_DATE_IN_PAST"])
    txt = fallbacks.explain(
        [{"duration_min": 400, "transfers": 1, "label": "recommended", "contains_simulated": True}]
    )
    assert "6 h 40 min" in txt and "Simulation" in txt
