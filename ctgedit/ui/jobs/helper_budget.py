"""One budget for the helper processes of every job in this process: Settings > Pages and
libraries > Helper processes is the most that work at once (settings.helper_limit).

What counts is what runs: every job helper process (infra/workers.track) and the open tabs'
genie helpers computing a request. The open tabs come first: each window always has its own
genie helper, and more join while there is room. A page job takes as many helpers as it wants
and there is room for when it starts, no more than free memory holds (settings.HELPER_MB: what
a helper of its kind takes), and always one, so it never waits for another job."""

from __future__ import annotations

import weakref

#: the open tabs' genie helper pools (GenieJobs): their working helpers count
_POOLS: "weakref.WeakSet" = weakref.WeakSet()


def limit() -> int:
    from ..prefs.settings import helper_limit

    return helper_limit()


def add_pool(pool) -> None:
    """A window's genie helper pool: its ``working()`` helpers count against the budget."""
    _POOLS.add(pool)


def _tabs_working() -> int:
    n = 0
    for pool in list(_POOLS):
        try:
            n += int(pool.working())
        except Exception:  # noqa: BLE001 -- swallow-ok: a pool being destroyed counts none
            pass
    return n


def in_use() -> int:
    """The helpers working now, of every job."""
    from ...infra import workers

    return workers.running_count() + _tabs_working()


def room(kind: str) -> int:
    """How many more helpers of a ``kind`` job (settings.HELPER_MB) may start now."""
    from ...infra.workers import free_memory_mb
    from ..prefs.settings import HELPER_MB

    left = limit() - in_use()
    free = free_memory_mb()  # (the helpers running have theirs already)
    if free is not None:
        left = min(left, int(free) // HELPER_MB[kind])
    return max(0, left)


def parts_for(pages: int, kind: str) -> int:
    """How many helpers a ``kind`` job over ``pages`` pages starts: one for each
    pages_per_helper pages, as far as the room goes, at least one."""
    from ..prefs.settings import page_job_parts

    return max(1, min(page_job_parts(pages), room(kind)))


def tab_may_add() -> bool:
    """Another genie helper may start working for an open tab (beyond its window's own; one
    that has to start looks at the free memory itself: GenieJobs._free_worker)."""
    return limit() > in_use()
