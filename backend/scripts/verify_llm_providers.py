"""Day-0 provider check (D-005): one tiny call per configured provider. Run by the user once keys exist —
it spends real (free-tier) quota: 1 chat call per LLM provider + 1 JSON-mode call, 1 embedding call.
Sends only a fixed synthetic prompt (no user or traveller data).

Usage: uv run python scripts/verify_llm_providers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import run_async  # noqa: E402

PROMPT = [{"role": "user", "content": 'Reply with JSON only: {"ok": true}'}]


async def main() -> int:
    from app.agents.llm.providers import build_providers
    from app.config import get_settings
    from app.rag.embeddings import embed

    failures = 0
    for name, p in build_providers().items():
        if not p.configured():
            print(f"[skip] {name}: {'no model' if p.api_key else 'no key'}")
            continue
        for json_mode in (False, True):
            try:
                r = await p.chat(PROMPT, json_mode=json_mode, max_tokens=20, request_timeout_s=20)
                ok = json_mode is False or json.loads(r.text).get("ok") is True
                print(
                    f"[{'ok' if ok else 'warn'}] {name} model={r.model} json_mode={json_mode} {r.latency_ms} ms"
                )
            except Exception as e:  # noqa: BLE001
                failures += 1
                print(f"[FAIL] {name} json_mode={json_mode}: {type(e).__name__}: {str(e)[:160]}")
    s = get_settings()
    try:
        v = await embed(["refund rules for cancelled trains"], timeout_s=20)
        dim_ok = len(v[0]) == s.embedding_dim
        print(
            f"[{'ok' if dim_ok else 'FAIL'}] cloudflare embeddings model={s.embedding_model} dim={len(v[0])}"
        )
        failures += 0 if dim_ok else 1
    except Exception as e:  # noqa: BLE001
        failures += 1
        print(f"[FAIL] cloudflare embeddings: {type(e).__name__}: {str(e)[:160]}")
    print("Record results in docs/DECISIONS.md D-005 (model IDs, JSON mode support, observed limits).")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_async(main()))
