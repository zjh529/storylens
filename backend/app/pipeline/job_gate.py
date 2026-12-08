import asyncio
from collections.abc import Awaitable, Callable

from app.core.config import settings


class BookJobGate:
    """In-process limit on book processing.

    The semaphore caps how many books run at once. Membership in ``_inflight``
    is single-flight per book, including jobs that are still waiting for the
    semaphore, so a second retry or reprocess cannot start another job.
    State is process-local. Run one API worker; a second process would not
    see this set.
    """

    def __init__(self, max_concurrent: int) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be at least 1")
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._inflight: set[int] = set()
        self._lock = asyncio.Lock()

    async def try_acquire(self, novel_id: int) -> bool:
        async with self._lock:
            if novel_id in self._inflight:
                return False
            self._inflight.add(novel_id)
            return True

    async def release(self, novel_id: int) -> None:
        async with self._lock:
            self._inflight.discard(novel_id)

    async def run_acquired(self, novel_id: int, worker: Callable[[], Awaitable[None]]) -> None:
        """Run a job that ``try_acquire`` already accepted, then release it."""
        try:
            async with self._semaphore:
                await worker()
        finally:
            await self.release(novel_id)


_gate: BookJobGate | None = None
_gate_limit: int | None = None


def get_job_gate() -> BookJobGate:
    global _gate, _gate_limit
    limit = settings.max_concurrent_books
    if _gate is None or _gate_limit != limit:
        _gate = BookJobGate(limit)
        _gate_limit = limit
    return _gate


def reset_job_gate() -> None:
    global _gate, _gate_limit
    _gate = None
    _gate_limit = None
