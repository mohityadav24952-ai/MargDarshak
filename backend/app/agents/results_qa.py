"""Questions about the results shown ("why is option 2 slower?") — the planner's `select` intent (D-022).

A bounded tool loop (router.complete_tools) over read-only, session-scoped tools (app/agents/tools.py). The
answer is accepted only if every rupee amount, clock time and option number in it appears in what the tools
returned in this turn; otherwise, or when no LLM is available, a deterministic answer built from the stored
options is used. Input is PII-scrubbed user text, so the task never routes to Gemini.
"""

from __future__ import annotations

import re
from typing import Any

from app.agents.llm.router import AllProvidersFailed, Router
from app.agents.planner_graph import prompt
from app.agents.tools import TOOL_SPECS, ResultsContext, facts_text

MONEY = re.compile(r"(?:₹|rs\.?|inr)\s*([\d][\d,]*)", re.I)
CLOCK = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
OPTION_REF = re.compile(r"\boption\s*#?\s*(\d{1,2})\b", re.I)
NUMBER = re.compile(r"\d[\d,]*")


def grounded(answer: str, facts: str, n_options: int) -> bool:
    """True if every rupee amount, HH:MM time and option number in `answer` is backed by `facts`."""
    fact_numbers = {m.replace(",", "") for m in NUMBER.findall(facts)}
    for m in MONEY.finditer(answer):
        if m.group(1).replace(",", "") not in fact_numbers:
            return False
    fact_times = {f"{int(h):02d}:{mm}" for h, mm in CLOCK.findall(facts)}
    for h, mm in CLOCK.findall(answer):
        if f"{int(h):02d}:{mm}" not in fact_times:
            return False
    return all(1 <= int(m.group(1)) <= n_options for m in OPTION_REF.finditer(answer))


def _pick(question: str, summary: list[dict[str, Any]]) -> dict[str, Any] | None:
    q = question.lower()
    m = OPTION_REF.search(q) or re.search(r"\b(?:route|#)\s*(\d{1,2})\b", q)
    if m and 1 <= int(m.group(1)) <= len(summary):
        return summary[int(m.group(1)) - 1]
    if re.search(r"cheap|sasta|lowest price|kam paise", q):
        return min(summary, key=lambda o: _price_key(o["price"]))
    if re.search(r"fast|quick|jaldi|shortest", q):
        return min(summary, key=lambda o: _minutes(o["duration"]))
    return None


def _price_key(price: str | None) -> int:
    nums = NUMBER.findall(price or "")
    return int(nums[0].replace(",", "")) if nums else 10**12


def _minutes(d: str | None) -> int:
    nums = [int(x) for x in re.findall(r"\d+", d or "")]
    return nums[0] * 60 + nums[1] if len(nums) == 2 else 10**9


def _describe(o: dict[str, Any]) -> str:
    label = f" ({o['label']})" if o.get("label") else ""
    sim = " Simulated (demo) inventory." if o.get("simulated") else ""
    route = " → ".join(x for x in o.get("route") or [] if x)
    return (
        f"Option {o['option']}{label}: {o['price'] or 'price unavailable'} ({o['data_sources']}), "
        f"{o['duration']}, {o['changes']} change{'s' if o['changes'] != 1 else ''}, "
        f"departs {o['departs'] or 'time flexible'}, arrives {o['arrives'] or 'time flexible'}"
        f"{', via ' + route if route else ''}.{sim}"
    )


def fallback_answer(question: str, summary: list[dict[str, Any]]) -> str:
    """Deterministic answer from stored options only (no LLM)."""
    if not summary:
        return "There are no results for this search yet. Once a search finishes, ask me about any option."
    picked = _pick(question, summary)
    if picked:
        return _describe(picked) + " Open the option to see each leg and connection."
    top = " ".join(_describe(o) for o in summary[:3])
    return f"{top} Open an option to see why it ranks where it does."


async def answer(
    router: Router,
    question: str,
    history: list[dict[str, str]],
    ctx: ResultsContext,
    today: str,
) -> tuple[str, dict[str, Any]]:
    """Returns (reply, trace). `question` is already PII-scrubbed."""
    summary = ctx.summary()
    if not ctx.options or not router.available():
        return fallback_answer(question, summary), {"task": "answer_about_results", "fallback": "template"}
    seen: list[dict[str, Any]] = []

    async def execute(name: str, arguments: str) -> dict[str, Any]:
        result = await ctx.execute(name, arguments)
        seen.append(result)
        return result

    messages = [
        {"role": "system", "content": prompt("answer_about_results", today=today)},
        *history,
        {"role": "user", "content": question},
    ]
    try:
        res = await router.complete_tools("answer_about_results", messages, TOOL_SPECS, execute)
    except AllProvidersFailed:
        return fallback_answer(question, summary), {"task": "answer_about_results", "fallback": "template"}
    text = res.text.strip()[:900]
    facts = "\n".join(facts_text(r) for r in seen)
    if not seen or not grounded(text, facts, len(ctx.options)):
        # an answer that used no tool, or quotes a number no tool returned, is not shown
        return fallback_answer(question, summary), res.trace() | {
            "task": "answer_about_results",
            "fallback": "ungrounded",
        }
    return text, res.trace() | {"task": "answer_about_results"}
