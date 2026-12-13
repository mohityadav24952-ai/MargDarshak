"""Chat turns for the Travel Planner (§3.2, §9.2 POST /planner/sessions/{id}/messages).

The user's text is PII-scrubbed before it is stored, classified, extracted or embedded; only the scrubbed text
is kept in chat_messages. Requirements change only through RequirementsPatch + the deterministic validator;
a complete set starts the same background search the form uses.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.agents import planner_graph
from app.agents.llm.router import Router, get_router
from app.agents.places import make_lookup
from app.db_models import ChatMessage, SearchSession
from app.domain.models import RequirementsPatch, TripRequirements
from app.errors import ValidationFailed
from app.repositories import search as repo
from app.security.pii import scrub
from app.services import requirements_service, search_service

MAX_TEXT = 1000


async def policy_answer(db: AsyncSession, router: Router, question: str) -> dict[str, Any]:
    from app.rag.answer import answer
    from app.rag.retriever import retrieve

    return await answer(router, question, lambda q: retrieve(db, q))


async def turn(
    db: AsyncSession,
    ss: SearchSession,
    text: str,
    intent: str | None = None,
    router: Router | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    if not text.strip() or len(text) > MAX_TEXT:
        raise ValidationFailed(f"Message must be 1–{MAX_TEXT} characters.")
    router = router or get_router()
    today = today or clock.today_ist()
    s = scrub(text)
    db.add(
        ChatMessage(
            search_session_id=ss.id,
            role="user",
            content=s.text,
            meta={"pii_removed": s.found} if s.had_pii else {},
            created_at=clock.now(),
        )
    )
    await db.flush()
    ref = await search_service.get_ref(db)
    lookup = make_lookup(ref)

    async def validate(current: dict, patch: dict):
        cur = TripRequirements.model_validate(current or {})
        new = requirements_service.apply_patch(cur, RequirementsPatch.model_validate(patch))
        state = (
            await search_service.put_requirements(db, ss, new)
            if patch
            else await search_service._state(db, ss)
        )
        return (
            state.requirements.model_dump(mode="json", by_alias=True),
            state.missing_fields,
            state.conflicts,
            state.status == "ready" and bool(patch),
        )

    async def rag(q: str):
        out = await policy_answer(db, router, q)
        return out["answer"], out["citations"]

    graph = planner_graph.build_graph(router, lookup=lookup, validate=validate, rag=rag, today=today)
    out = await graph.ainvoke(
        {
            "search_session_id": str(ss.id),
            "is_demo": ss.is_demo,
            "last_user_text": s.text,
            "explicit_intent": intent,
            "requirements": ss.requirements or {},
            "requirements_version": ss.requirements_version,
            "llm_trace": [],
            "today": today.isoformat(),
        }
    )
    run_id = None
    if out.get("start_search"):
        started = await search_service.start_search(db, ss)
        run_id = started.run_id
    reply = out.get("reply") or "Okay."
    db.add(
        ChatMessage(
            search_session_id=ss.id,
            role="assistant",
            content=reply,
            meta={
                "citations": out.get("citations") or [],
                "intent": out.get("intent"),
                "llm": out.get("llm_trace") or [],
                "run_id": str(run_id) if run_id else None,
            },
            created_at=clock.now(),
        )
    )
    await db.commit()
    used_llm = any("provider" in t for t in out.get("llm_trace") or [])
    return {
        "reply": reply,
        "intent": out.get("intent"),
        "citations": out.get("citations") or [],
        "run_id": run_id,
        "state": await search_service._state(db, ss),
        "llm_available": router.available(),
        "used_llm": used_llm,
        "pii_removed": sorted(s.found),
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at, "meta": m.meta}
            for m in await repo.messages(db, ss.id)
        ],
    }
