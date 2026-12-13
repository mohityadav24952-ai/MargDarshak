"""Registry of async startup hooks (startup recovery, registry sync). Filled by later phases."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

HOOKS: list[Callable[[], Awaitable[None]]] = []


def register(fn: Callable[[], Awaitable[None]]) -> Callable[[], Awaitable[None]]:
    if fn not in HOOKS:
        HOOKS.append(fn)
    return fn
