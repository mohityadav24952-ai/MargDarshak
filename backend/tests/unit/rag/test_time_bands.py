"""Time-band guard for refund answers (D-022): a generated answer must apply the band that contains the time
the question states, both in what it cites and in the band it names first. Offline: respx-mocked LLM."""

from datetime import date

import httpx
import pytest
import respx

from app.agents.llm.providers import ChatProvider
from app.agents.llm.router import Router
from app.rag import answer as ans
from app.rag import guard
from app.rag.retriever import Passage

H = "Train ticket cancellation and refund > Confirmed tickets: "
BANDS = {
    "gt48": H + "more than 48 hours before departure",
    "b48": H + "between 48 hours and 12 hours before departure",
    "b12": H + "between 12 hours and 4 hours before departure",
    "lt4": H + "less than 4 hours before departure or after the chart is prepared",
}


@pytest.mark.parametrize(
    ("q", "hours"),
    [
        ("3AC ticket 10 ghante pehle cancel karu to?", 10),
        ("cancel 30 hours before departure", 30),
        ("I cancel 3 days before the journey", 72),
        ("2 din pehle cancel", 48),
        ("refund for a waitlisted ticket?", None),
        ("3AC refund rules", None),
    ],
)
def test_question_hours(q, hours):
    assert guard.question_hours(q) == hours


def test_bands_from_headings_and_answers():
    assert guard.band(BANDS["b12"]) == (4, 12) and guard.band(BANDS["lt4"]) == (0, 4)
    assert guard.band(BANDS["gt48"]) == (48, float("inf")) and guard.band("Refunds > Waitlisted") is None
    assert guard.band("Between 12 and 4 hours before departure: 50%") == (4, 12)
    assert guard.bands_consistent("cancel 10 hours before", [BANDS["b12"]])
    assert not guard.bands_consistent("cancel 2 hours before", [BANDS["b12"]])
    assert guard.bands_consistent("cancel 2 hours before", ["Refunds > Waitlisted"])  # no band: not judged
    assert guard.bands_consistent("refund rules?", [BANDS["gt48"]])  # no time in question: not judged
    assert not guard.answer_band_ok("cancel 2 hours before", "Between 12 and 4 hours before departure: 50%.")
    assert guard.answer_band_ok("cancel 10 hours before", "Between 12 and 4 hours before departure: 50%.")
    headings = [BANDS["gt48"], BANDS["lt4"], BANDS["b12"]]
    assert guard.band_first("10 ghante pehle", headings) == [2, 0, 1]


P = [
    Passage(
        k,
        BANDS[k],
        "rule text",
        "Indian Railways refund (summary)",
        "IR",
        "https://x",
        date(2026, 12, 14),
        "summary",
    )
    for k in ("gt48", "lt4", "b12")
]


async def retrieve(q):
    return P, True


def router():
    return Router(
        {"groq": ChatProvider("groq", "https://groq.test/v1", "k", {"default": "m"})},
        budgets={},
        disabled=False,
    )


def reply(answer, cites):
    import json

    body = json.dumps({"answer": answer, "citations": cites})
    return httpx.Response(200, json={"choices": [{"message": {"content": body}}]})


@respx.mock
async def test_wrong_band_answer_falls_back_to_matching_passage_first():
    respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=reply("More than 48 hours before departure: a flat ₹180 is deducted.", ["gt48"])
    )
    out = await ans.answer(router(), "3AC ticket 10 ghante pehle cancel karu to kitna refund?", retrieve)
    assert out["mode"] == "passages_only"
    assert out["citations"][0]["id"] == "b12"  # the band that contains 10 hours is shown first


@respx.mock
async def test_answer_naming_wrong_band_is_rejected_even_with_a_matching_citation():
    respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=reply("Between 12 and 4 hours before departure: 50% is deducted.", ["b12", "lt4"])
    )
    out = await ans.answer(router(), "Confirmed 3AC, cancelling 2 hours before departure. Refund?", retrieve)
    assert out["mode"] == "passages_only" and out["citations"][0]["id"] == "lt4"


@respx.mock
async def test_matching_band_answer_is_accepted():
    route = respx.post("https://groq.test/v1/chat/completions").mock(
        return_value=reply("Between 12 and 4 hours before departure: 50% of the fare is deducted.", ["b12"])
    )
    out = await ans.answer(router(), "3AC ticket 10 ghante pehle cancel?", retrieve)
    assert out["mode"] == "generated" and [c["id"] for c in out["citations"]] == ["b12"]
    import json

    prompt = json.loads(route.calls[0].request.content)["messages"][0]["content"]
    assert prompt.index("[b12]") < prompt.index("[gt48]")  # matching band first in the prompt
