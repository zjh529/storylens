import asyncio

import pytest

from app.pipeline.job_gate import BookJobGate


@pytest.mark.asyncio
async def test_gate_rejects_a_second_job_for_the_same_book_and_limits_concurrency() -> None:
    gate = BookJobGate(1)
    first_started = asyncio.Event()
    release_first = asyncio.Event()
    second_started = asyncio.Event()

    async def first_worker() -> None:
        first_started.set()
        await release_first.wait()

    async def second_worker() -> None:
        second_started.set()

    assert await gate.try_acquire(1)
    first_task = asyncio.create_task(gate.run_acquired(1, first_worker))
    await first_started.wait()
    assert await gate.try_acquire(1) is False

    assert await gate.try_acquire(2)
    second_task = asyncio.create_task(gate.run_acquired(2, second_worker))
    await asyncio.sleep(0.05)
    assert not second_started.is_set()

    release_first.set()
    await first_task
    await asyncio.wait_for(second_task, timeout=1)
    assert second_started.is_set()
    assert await gate.try_acquire(1)
    await gate.release(1)
    assert await gate.try_acquire(2)
    await gate.release(2)
