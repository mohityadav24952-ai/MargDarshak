"""Day-0 provider check (D-005): one tiny call per configured provider. Run by the user once keys exist —
it spends real (free-tier) quota: 1 chat call per LLM provider + 1 JSON-mode call, 1 embedding call.
Sends only a fixed synthetic prompt (no user or traveller data).

Usage: uv run python scripts/verify_llm_providers.py [--features]
  --features  also checks (synthetic data only): Groq strict JSON schema (1 call) and a tool round-trip on
              each tool-capable provider (about 2 calls each). Gemini is skipped: tool tasks carry user text.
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
    if "--features" in sys.argv:
        failures += await features()
    print("Record results in docs/DECISIONS.md D-005 (model IDs, JSON mode support, observed limits).")
    return 1 if failures else 0


async def features() -> int:
    from app.agents.llm.providers import build_providers
    from app.agents.llm.schemas import schema_for

    failures = 0
    providers = build_providers()
    groq = providers["groq"]
    if groq.configured():
        try:
            r = await groq.chat(
                [
                    {"role": "system", "content": 'Classify. Reply JSON {"intent": ...}.'},
                    {"role": "user", "content": "What is the refund rule for a cancelled 3AC ticket?"},
                ],
                size="small",
                json_schema=schema_for("classify_intent"),
                max_tokens=60,
                request_timeout_s=20,
            )
            intent = json.loads(r.text).get("intent")
            print(
                f"[{'ok' if intent == 'policy' else 'warn'}] groq strict schema model={r.model} intent={intent}"
            )
        except Exception as e:  # noqa: BLE001
            failures += 1
            print(f"[FAIL] groq strict schema: {type(e).__name__}: {str(e)[:160]}")
    tool = {
        "type": "function",
        "function": {
            "name": "get_search_results",
            "description": "List the route options of the user's search.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    }
    fake = {
        "options": [
            {"option": 1, "price": "₹450", "duration": "5 h 0 min"},
            {"option": 2, "price": "₹300", "duration": "7 h 10 min"},
        ]
    }
    for name in ("groq", "cloudflare"):
        p = providers[name]
        if not p.configured():
            continue
        msgs = [
            {"role": "system", "content": "Answer using the tool. One sentence."},
            {"role": "user", "content": "Which option is cheapest?"},
        ]
        try:
            r1 = await p.chat(msgs, tools=[tool], tool_choice="auto", max_tokens=200, request_timeout_s=25)
            if not r1.tool_calls:
                print(f"[warn] {name} tools: answered without calling the tool")
                continue
            msgs += [r1.message] + [
                {"role": "tool", "tool_call_id": c.id, "content": json.dumps(fake, ensure_ascii=False)}
                for c in r1.tool_calls
            ]
            r2 = await p.chat(msgs, tools=[tool], tool_choice="none", max_tokens=200, request_timeout_s=25)
            good = "2" in r2.text or "300" in r2.text
            print(
                f"[{'ok' if good else 'warn'}] {name} tools model={r2.model} called={r1.tool_calls[0].name} "
                f"answer_mentions_option2={good}"
            )
        except Exception as e:  # noqa: BLE001
            failures += 1
            print(f"[FAIL] {name} tools: {type(e).__name__}: {str(e)[:160]}")
    return failures


if __name__ == "__main__":
    raise SystemExit(run_async(main()))
