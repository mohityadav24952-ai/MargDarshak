"""RAG end to end without network: hybrid retrieval + RRF, fallbacks, and the passages reaching the LLM."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from types import SimpleNamespace

from app.agents.llm.router import AllProvidersFailed
from app.rag import answer as ans
from app.rag import retriever as rt
from app.rag.embeddings import EmbeddingUnavailable

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def _row(i, heading, content):
    return SimpleNamespace(
        id=i,
        heading_path=heading,
        content=content,
        title=f"Doc {i}",
        publisher="IR",
        source_url=f"https://example.gov/{i}",
        fetched_at=NOW,
        content_kind="summary",
    )


ROWS = {
    "a": _row(
        "a",
        "Refunds > Confirmed tickets",
        "Confirmed train tickets cancelled 48 hours before departure lose a flat fee.",
    ),
    "b": _row("b", "Refunds > Waitlisted", "Waitlisted tickets are refunded minus clerkage."),
    "c": _row("c", "Baggage", "Free baggage allowance depends on class."),
}


class FakeDb:
    def __init__(self, fts=("a", "b"), vec=("c", "a"), vec_error=False):
        self.fts, self.vec, self.vec_error, self.sql = list(fts), list(vec), vec_error, []

    @contextlib.asynccontextmanager
    async def begin_nested(self):
        yield

    async def execute(self, stmt, params):
        q = str(stmt)
        self.sql.append(q)
        if "<=>" in q:
            if self.vec_error:
                raise RuntimeError("vector index unavailable")
            ids = self.vec
        elif "c.heading_path" in q:
            return SimpleNamespace(all=lambda: [ROWS[i] for i in params["ids"] if i in ROWS])
        else:
            ids = self.fts
        return SimpleNamespace(all=lambda ids=ids: [(i,) for i in ids])


async def _emb(texts):
    return [[0.1, 0.2]]


async def test_hybrid_retrieval_fuses_vector_and_text_rankings_with_rrf():
    passages, used = await rt.retrieve(FakeDb(), "refund for confirmed ticket", embedder=_emb)
    assert used is True
    assert [p.id for p in passages][:1] == ["a"]  # ranked by both lists, so first after fusion
    assert {p.id for p in passages} == {"a", "b", "c"}


async def test_embedding_unavailable_or_failing_falls_back_to_full_text():
    async def down(texts):
        raise EmbeddingUnavailable("no key")

    async def boom(texts):
        raise TimeoutError("embedder timed out")

    for emb in (down, boom):
        passages, used = await rt.retrieve(FakeDb(), "refund", embedder=emb)
        assert used is False and [p.id for p in passages] == ["a", "b"]


async def test_vector_query_error_keeps_full_text_results():
    passages, used = await rt.retrieve(FakeDb(vec_error=True), "refund", embedder=_emb)
    assert used is False and [p.id for p in passages] == ["a", "b"]


async def test_nothing_found_returns_no_passages():
    passages, _ = await rt.retrieve(FakeDb(fts=(), vec=()), "zzz", embedder=_emb)
    assert passages == []


class CapturingRouter:
    def __init__(self, reply=None, fail=False):
        self.reply, self.fail, self.messages = reply, fail, None

    async def complete_json(self, task, messages, validate):
        self.messages = messages
        if self.fail:
            raise AllProvidersFailed(task, [])
        return validate(self.reply), SimpleNamespace(trace=lambda: {})


async def _retrieve(q):
    return await rt.retrieve(FakeDb(), q, embedder=_emb)


async def test_retrieved_passages_reach_the_llm_and_answer_is_cited():
    r = CapturingRouter({"answer": "A flat fee applies [a].", "citations": ["a", "zz"]})
    out = await ans.answer(r, "What is the refund for a confirmed ticket?", _retrieve)
    system = r.messages[0]["content"]
    assert "[a]" in system and "lose a flat fee" in system and "[b]" in system
    assert out["mode"] == "generated" and [c["id"] for c in out["citations"]] == ["a"]
    assert out["citations"][0]["source_url"] == "https://example.gov/a"


async def test_traveller_details_are_scrubbed_before_retrieval_and_the_llm():
    seen = {}

    async def spy(q):
        seen["q"] = q
        return await _retrieve(q)

    r = CapturingRouter({"answer": "Fee applies [a].", "citations": ["a"]})
    await ans.answer(r, "My phone is 9876543210, refund rules for confirmed ticket?", spy)
    assert "9876543210" not in seen["q"] and "9876543210" not in str(r.messages)


async def test_llm_down_returns_the_passages_with_citations():
    out = await ans.answer(CapturingRouter(fail=True), "refund for confirmed ticket", _retrieve)
    assert out["mode"] != "generated" and out["citations"] and out["citations"][0]["id"] == "a"
