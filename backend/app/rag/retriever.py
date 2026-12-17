"""Hybrid retrieval (§3.7): pgvector cosine top 8 + Postgres full-text top 8, merged with reciprocal-rank
fusion to the top 5. Without embeddings: full-text only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag import guard
from app.rag.embeddings import EmbeddingUnavailable, embed

log = structlog.get_logger()

K_EACH = 8
TOP = 5
RRF_K = 60


@dataclass
class Passage:
    id: str
    heading_path: str
    content: str
    title: str
    publisher: str
    source_url: str
    fetched_at: date
    content_kind: str
    score: float = 0.0


def rrf(*rankings: list[str], k: int = RRF_K, top: int = TOP) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for pos, cid in enumerate(ranking):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + pos + 1)
    return [cid for cid, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))][:top]


SELECT = """
SELECT c.id::text AS id, c.heading_path, c.content, d.title, d.publisher, d.source_url, d.fetched_at, d.content_kind
FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id
WHERE d.is_active AND c.id::text = ANY(:ids)
"""
FTS = """
SELECT c.id::text FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id
WHERE d.is_active AND c.tsv @@ websearch_to_tsquery('english', :q)
ORDER BY ts_rank(c.tsv, websearch_to_tsquery('english', :q)) DESC LIMIT :k
"""
FTS_OR = """
SELECT c.id::text FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id
WHERE d.is_active AND c.tsv @@ to_tsquery('english', :q)
ORDER BY ts_rank(c.tsv, to_tsquery('english', :q)) DESC LIMIT :k
"""
VEC = """
SELECT c.id::text FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id
WHERE d.is_active AND c.embedding IS NOT NULL
ORDER BY c.embedding <=> CAST(:v AS vector) LIMIT :k
"""


def or_query(q: str) -> str:
    words = [w for w in "".join(ch if ch.isalnum() else " " for ch in q.lower()).split() if len(w) > 2][:12]
    return " | ".join(words) or "policy"


async def retrieve(db: AsyncSession, question: str, embedder=embed) -> tuple[list[Passage], bool]:
    """Returns (passages, used_vectors)."""
    fts = [r[0] for r in (await db.execute(text(FTS), {"q": question, "k": K_EACH})).all()]
    if len(fts) < 3:
        extra = [r[0] for r in (await db.execute(text(FTS_OR), {"q": or_query(question), "k": K_EACH})).all()]
        fts += [x for x in extra if x not in fts]
    vec: list[str] = []
    used_vectors = False
    try:
        v = (await embedder([question]))[0]
        # A failed vector query must not abort the transaction the full-text results still need.
        async with db.begin_nested():
            vec = [r[0] for r in (await db.execute(text(VEC), {"v": str(v), "k": K_EACH})).all()]
        used_vectors = True
    except EmbeddingUnavailable:
        pass
    except Exception:  # noqa: BLE001 — embedder timeout/HTTP error or vector query error: full-text only
        log.warning("rag_vector_retrieval_failed")
        vec = []
    candidates = rrf(vec, fts, top=2 * K_EACH)
    if not candidates:
        return [], used_vectors
    rows = {r.id: r for r in (await db.execute(text(SELECT), {"ids": candidates})).all()}
    ids = candidates[:TOP]
    # A question that states a time before departure needs the rule for that band; if fusion ranked it below the
    # top 5, promote the best-ranked candidate whose band contains the time (D-022).
    hours = guard.question_hours(question)
    if hours is not None and not any(
        guard.band_matches(hours, rows[i].heading_path) for i in ids if i in rows
    ):
        match = next(
            (i for i in candidates[TOP:] if i in rows and guard.band_matches(hours, rows[i].heading_path)),
            None,
        )
        if match:
            ids = [match, *ids[: TOP - 1]]
    return [
        Passage(
            r.id, r.heading_path, r.content, r.title, r.publisher, r.source_url, r.fetched_at, r.content_kind
        )
        for i in ids
        if (r := rows.get(i))
    ], used_vectors
