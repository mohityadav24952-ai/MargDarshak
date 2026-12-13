"""LangGraph checkpointing (§3.5) — deliberately not required (D-013).

Both graphs run to completion within one request over state persisted in our own tables (search_sessions,
chat_messages, recovery_cases, approvals), so no checkpoint is needed for correctness and nothing depends on an
in-process graph surviving a Render restart. This helper exists for future multi-step graphs: it returns an
in-memory saver for tests and local runs; a Postgres saver can be plugged in here without touching callers.
"""

from __future__ import annotations


def memory_checkpointer():
    from langgraph.checkpoint.memory import InMemorySaver

    return InMemorySaver()
