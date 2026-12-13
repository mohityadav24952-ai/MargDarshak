"""Cloudflare Workers AI embeddings (768-dim, §3.6). User questions are scrubbed before embedding.
On any failure retrieval degrades to full-text only; nothing is faked."""

from __future__ import annotations

import httpx

from app.config import get_settings

DIM = 768


class EmbeddingUnavailable(Exception):
    pass


async def embed(
    texts: list[str], *, timeout_s: float = 5.0, client: httpx.AsyncClient | None = None
) -> list[list[float]]:
    s = get_settings()
    if not (s.cloudflare_account_id and s.cloudflare_api_token):
        raise EmbeddingUnavailable("cloudflare not configured")
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{s.cloudflare_account_id}/ai/run/{s.embedding_model}"
    )
    own = client is None
    client = client or httpx.AsyncClient(timeout=timeout_s)
    try:
        r = await client.post(
            url, json={"text": texts}, headers={"Authorization": f"Bearer {s.cloudflare_api_token}"}
        )
    except httpx.HTTPError as e:
        raise EmbeddingUnavailable(type(e).__name__) from e
    finally:
        if own:
            await client.aclose()
    if r.status_code != 200:
        raise EmbeddingUnavailable(f"status {r.status_code}")
    try:
        vecs = r.json()["result"]["data"]
    except (ValueError, KeyError, TypeError) as e:
        raise EmbeddingUnavailable("bad response") from e
    if len(vecs) != len(texts) or any(len(v) != DIM for v in vecs):
        raise EmbeddingUnavailable("unexpected embedding shape")
    return vecs
