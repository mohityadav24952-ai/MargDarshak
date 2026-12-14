"""Grounded policy answers with citations (§3.7). LLM down → the top passages themselves with citations."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from app.agents.llm.router import AllProvidersFailed, Router
from app.agents.planner_graph import prompt
from app.rag import guard
from app.rag.retriever import Passage
from app.security.pii import scrub

VERIFY_NOTE = "Policy as of {date}; verify with the operator before acting."


class RagOut(BaseModel):
    answer: str = Field(max_length=1500)
    citations: list[str] = Field(default_factory=list, max_length=8)


def citation(p: Passage) -> dict[str, Any]:
    return {
        "id": p.id,
        "title": p.title,
        "publisher": p.publisher,
        "source_url": p.source_url,
        "fetched_at": p.fetched_at.isoformat(),
        "heading": p.heading_path,
        "snippet": (p.content[:220] + "…") if len(p.content) > 220 else p.content,
        "note": VERIFY_NOTE.format(date=p.fetched_at.isoformat()),
    }


async def answer(router: Router, question: str, retrieve) -> dict[str, Any]:
    """retrieve(scrubbed_question) -> (passages, used_vectors)."""
    q = scrub(question).text
    if guard.out_of_scope(q):
        return {
            "answer": "That's a fare, availability or schedule question; I only answer policy questions. "
            "Run a search to see current options.",
            "citations": [],
            "mode": "out_of_scope",
        }
    passages, used_vectors = await retrieve(q)
    if not passages:
        return {
            "answer": "I couldn't find this in the policy documents I have. Please check with the operator.",
            "citations": [],
            "mode": "no_passages",
        }
    passages = [passages[i] for i in guard.band_first(q, [p.heading_path for p in passages])]
    ids = {p.id for p in passages}
    block = "\n\n".join(
        f"[{p.id}] {p.title} — {p.heading_path}\n{guard.sanitize(p.content)}" for p in passages
    )
    try:
        out, res = await router.complete_json(
            "rag_answer",
            [
                {"role": "system", "content": prompt("rag_answer", passages=block)},
                {"role": "user", "content": q},
            ],
            lambda d: RagOut.model_validate(d),
        )
        cited = guard.valid_citations(out.citations, ids)
        if not cited:  # an answer without a valid citation is not grounded: show passages instead
            raise AllProvidersFailed("rag_answer", [{"reason": "no_valid_citations"}])
        by_id = {p.id: p for p in passages}
        if not guard.bands_consistent(q, [by_id[c].heading_path for c in cited]) or not guard.answer_band_ok(
            q, out.answer
        ):
            # cited a rule for a different time before departure: show the matching passages instead
            raise AllProvidersFailed("rag_answer", [{"reason": "time_band_mismatch"}])
        return {
            "answer": out.answer.strip(),
            "citations": [citation(by_id[c]) for c in cited],
            "mode": "generated",
            "used_vectors": used_vectors,
            "llm": res.trace(),
        }
    except AllProvidersFailed:
        top = passages[:3]
        return {
            "answer": "Here are the most relevant passages from the policy documents:",
            "citations": [citation(p) for p in top],
            "mode": "passages_only",
            "used_vectors": used_vectors,
        }


_ = json
