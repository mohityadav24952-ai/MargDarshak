"""Registry of async startup hooks (startup recovery, registry sync). Filled by later phases."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

HOOKS: list[Callable[[], Awaitable[None]]] = []


def register(fn: Callable[[], Awaitable[None]]) -> Callable[[], Awaitable[None]]:
    if fn not in HOOKS:
        HOOKS.append(fn)
    return fn


async def _sync_providers() -> None:
    from app.providers.registry import sync_providers_mirror

    await sync_providers_mirror()


register(_sync_providers)


async def _recover_runner() -> None:
    from app.booking import runner

    await runner.recover()


register(_recover_runner)
