"""provider_cache get/set and age rules (§5.4). Flights served up to 7 days; amber after 24 h."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from sqlalchemy.dialects.postgresql import insert

from app import clock
from app.domain.provenance import CACHE_MAX_AGE

FLIGHT_TTL = CACHE_MAX_AGE
IGNAV_LINK_TTL = timedelta(hours=6)
LLM_TTL = timedelta(hours=24)


def cache_key(provider: str, **parts) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str)
    return f"{provider}:{hashlib.sha256(raw.encode()).hexdigest()[:32]}"


def usable(fetched_at: datetime, max_age: timedelta = CACHE_MAX_AGE) -> bool:
    return clock.now() - fetched_at <= max_age


class DbCache:
    async def get(self, key: str):
        from app.db import session_scope
        from app.db_models import ProviderCache

        async with session_scope() as db:
            row = await db.get(ProviderCache, key)
            if row is None or row.expires_at < clock.now():
                return None
            return row.response, row.fetched_at

    async def put(self, key, provider_id, query, response, fetched_at, expires_at):
        from app.db import session_scope
        from app.db_models import ProviderCache

        async with session_scope() as db:
            stmt = insert(ProviderCache).values(
                cache_key=key,
                provider_id=provider_id,
                query=query,
                response=response,
                fetched_at=fetched_at,
                expires_at=expires_at,
            )
            await db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["cache_key"],
                    set_={
                        "response": stmt.excluded.response,
                        "fetched_at": stmt.excluded.fetched_at,
                        "expires_at": stmt.excluded.expires_at,
                        "query": stmt.excluded.query,
                    },
                )
            )
