from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import main as main_module
from app.models import Novel, NovelStatus
from app.pipeline.persistence import INTERRUPTED_PROCESSING_ERROR, fail_interrupted_processing


async def _create_novel(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    title: str,
    status: NovelStatus,
    total_chapters: int,
    processed_chapters: int,
    error_message: str | None = None,
) -> int:
    async with session_factory.begin() as session:
        novel = Novel(
            title=title,
            source_filename=f"{title}.txt",
            status=status,
            total_chapters=total_chapters,
            processed_chapters=processed_chapters,
            error_message=error_message,
            processing_warnings=[],
        )
        session.add(novel)
        await session.flush()
        return novel.id


async def _load(session_factory: async_sessionmaker[AsyncSession], novel_id: int) -> Novel:
    async with session_factory() as session:
        novel = await session.scalar(select(Novel).where(Novel.id == novel_id))
        assert novel is not None
        return novel


@pytest.mark.asyncio
async def test_recovery_fails_only_processing_novels_and_keeps_progress(
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    stuck_id = await _create_novel(
        sqlite_session_factory,
        title="stuck",
        status=NovelStatus.PROCESSING,
        total_chapters=5,
        processed_chapters=3,
    )
    ready_id = await _create_novel(
        sqlite_session_factory,
        title="ready",
        status=NovelStatus.READY,
        total_chapters=2,
        processed_chapters=2,
    )
    failed_id = await _create_novel(
        sqlite_session_factory,
        title="failed",
        status=NovelStatus.FAILED,
        total_chapters=4,
        processed_chapters=1,
        error_message="simulated provider failure",
    )

    recovered = await fail_interrupted_processing(sqlite_session_factory)

    assert recovered == [stuck_id]
    stuck = await _load(sqlite_session_factory, stuck_id)
    assert stuck.status is NovelStatus.FAILED
    assert stuck.error_message == INTERRUPTED_PROCESSING_ERROR
    assert stuck.processed_chapters == 3
    assert stuck.total_chapters == 5

    ready = await _load(sqlite_session_factory, ready_id)
    assert ready.status is NovelStatus.READY
    assert ready.error_message is None

    failed = await _load(sqlite_session_factory, failed_id)
    assert failed.status is NovelStatus.FAILED
    assert failed.error_message == "simulated provider failure"

    assert await fail_interrupted_processing(sqlite_session_factory) == []


@pytest.mark.asyncio
async def test_lifespan_runs_recovery_on_startup(
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stuck_id = await _create_novel(
        sqlite_session_factory,
        title="stuck",
        status=NovelStatus.PROCESSING,
        total_chapters=3,
        processed_chapters=0,
    )
    monkeypatch.setattr(main_module, "async_session_factory", sqlite_session_factory)

    async with main_module.lifespan(FastAPI()):
        stuck = await _load(sqlite_session_factory, stuck_id)
        assert stuck.status is NovelStatus.FAILED
        assert stuck.error_message == INTERRUPTED_PROCESSING_ERROR
        assert stuck.processed_chapters == 0


@pytest.mark.asyncio
async def test_lifespan_still_starts_when_recovery_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @asynccontextmanager
    async def broken_factory() -> AsyncIterator[AsyncSession]:
        raise RuntimeError("database unavailable")
        yield  # pragma: no cover

    monkeypatch.setattr(main_module, "async_session_factory", broken_factory)

    started = False
    async with main_module.lifespan(FastAPI()):
        started = True
    assert started
