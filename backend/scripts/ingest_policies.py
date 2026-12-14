"""Ingest backend/data/policies/*.md into policy_documents/policy_chunks (§3.7). Idempotent by content hash:
unchanged documents are skipped; changed ones are re-chunked and re-embedded. Embeddings use Cloudflare
Workers AI (768-dim); if unavailable, chunks are stored without vectors (full-text retrieval still works) and
`--embed-missing` can fill them later.

Usage: uv run python scripts/ingest_policies.py [--dry-run] [--embed-missing]
"""

from __future__ import annotations

import argparse
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import run_async  # noqa: E402
from app.rag import chunking  # noqa: E402

POLICY_DIR = ROOT / "data" / "policies"
BATCH = 16


def load() -> list[chunking.Doc]:
    return [chunking.parse(p.read_text(encoding="utf-8")) for p in sorted(POLICY_DIR.glob("*.md"))]


async def _embed(texts: list[str]) -> list[list[float]] | None:
    from app.rag.embeddings import EmbeddingUnavailable, embed

    out: list[list[float]] = []
    try:
        for i in range(0, len(texts), BATCH):
            out += await embed(texts[i : i + BATCH], timeout_s=20)
    except EmbeddingUnavailable as e:
        print(f"  embeddings unavailable ({e}); storing chunks without vectors")
        return None
    return out


async def main(dry_run: bool, embed_missing: bool) -> None:
    docs = load()
    for d in docs:
        print(f"{d.meta['slug']}: {len(chunking.chunk(d))} chunks ({d.meta['content_kind']})")
    if dry_run:
        return
    from sqlalchemy import delete, select, update

    from app.db import get_engine, init_engine, session_scope
    from app.db_models import PolicyChunk, PolicyDocument

    if get_engine() is None:
        init_engine()
    async with session_scope() as db:
        for d in docs:
            m = d.meta
            existing = (
                await db.execute(select(PolicyDocument).where(PolicyDocument.slug == m["slug"]))
            ).scalar_one_or_none()
            if existing and existing.content_hash == d.content_hash:
                print(f"  {m['slug']}: unchanged")
                continue
            if existing:
                await db.execute(delete(PolicyChunk).where(PolicyChunk.document_id == existing.id))
                doc = existing
            else:
                doc = PolicyDocument(id=uuid.uuid4(), slug=m["slug"])
                db.add(doc)
            doc.title, doc.publisher, doc.doc_type = m["title"], m["publisher"], m["doc_type"]
            doc.content_kind, doc.source_url, doc.version_label = (
                m["content_kind"],
                m["source_url"],
                str(m["version_label"]),
            )
            doc.fetched_at = (
                m["fetched_at"]
                if isinstance(m["fetched_at"], date)
                else date.fromisoformat(str(m["fetched_at"]))
            )
            doc.content_hash, doc.is_active = d.content_hash, True
            await db.flush()
            chunks = chunking.chunk(d)
            vecs = await _embed([f"{c.heading_path}\n{c.content}" for c in chunks])
            for c, v in zip(chunks, vecs or [None] * len(chunks), strict=True):
                db.add(
                    PolicyChunk(
                        id=uuid.uuid4(),
                        document_id=doc.id,
                        chunk_index=c.index,
                        heading_path=c.heading_path,
                        content=c.content,
                        embedding=v,
                    )
                )
            print(f"  {m['slug']}: stored {len(chunks)} chunks{' with vectors' if vecs else ''}")
        slugs = [d.meta["slug"] for d in docs]
        await db.execute(
            update(PolicyDocument).where(PolicyDocument.slug.not_in(slugs)).values(is_active=False)
        )
        if embed_missing:
            rows = (
                (await db.execute(select(PolicyChunk).where(PolicyChunk.embedding.is_(None)))).scalars().all()
            )
            vecs = await _embed([f"{r.heading_path}\n{r.content}" for r in rows]) if rows else None
            for r, v in zip(rows, vecs or [], strict=False):
                r.embedding = v
            print(f"  embedded {len(vecs or [])} missing chunks")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--embed-missing", action="store_true")
    a = ap.parse_args()
    run_async(main(a.dry_run, a.embed_missing))
