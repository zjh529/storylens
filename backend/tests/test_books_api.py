from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api import books as books_api
from app.core.config import settings
from app.db.session import get_session
from app.main import app
from app.models import Novel, NovelStatus
from app.pipeline.job_gate import get_job_gate


def _stored_txt_names(directory: Path) -> set[str]:
    return {path.name for path in directory.glob("*.txt")}


@pytest.mark.asyncio
async def test_upload_returns_processing_and_exposes_status(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    processed: list[tuple[int, Path | None]] = []

    async def fake_process_book(novel_id: int, source_path: Path | None = None) -> None:
        processed.append((novel_id, source_path))

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with sqlite_session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(books_api, "process_book", fake_process_book)
    app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/books",
                data={"title": "Demo Novel", "author": "Demo Author"},
                files={
                    "file": (
                        "demo.txt",
                        b"Chapter 1 Start\nA short chapter.",
                        "text/plain",
                    )
                },
            )
            assert response.status_code == 202
            payload: dict[str, Any] = response.json()
            assert payload["status"] == "processing"
            novel_id = payload["novel_id"]

            status_response = await client.get(f"/api/books/{novel_id}/status")
            assert status_response.status_code == 200
            assert status_response.json() == {
                "novel_id": novel_id,
                "status": "processing",
                "total_chapters": 0,
                "processed_chapters": 0,
                "error_message": None,
                "chapter_detection": None,
                "processing_warnings": [],
                "llm_usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "call_count": 0,
                },
            }
    finally:
        app.dependency_overrides.clear()

    assert processed == [(novel_id, tmp_path / f"{novel_id}.txt")]
    assert (tmp_path / f"{novel_id}.txt").read_bytes() == (b"Chapter 1 Start\nA short chapter.")


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_and_empty_files(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def override_session() -> AsyncIterator[AsyncSession]:
        async with sqlite_session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            unsupported = await client.post(
                "/api/books", files={"file": ("demo.pdf", b"pdf", "application/pdf")}
            )
            empty = await client.post(
                "/api/books", files={"file": ("empty.txt", b"", "text/plain")}
            )
    finally:
        app.dependency_overrides.clear()

    assert unsupported.status_code == 415
    assert empty.status_code == 400
    async with sqlite_session_factory() as session:
        count = await session.scalar(select(func.count()).select_from(Novel))
        assert count == 0


@pytest.mark.asyncio
async def test_identical_upload_points_at_existing_book_unless_forced(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_process_book(novel_id: int, source_path: Path | None = None) -> None:
        return None

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with sqlite_session_factory() as session:
            yield session

    payload = b"Chapter 1 Start\nThe same bytes."
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(books_api, "process_book", fake_process_book)
    app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            first = await client.post(
                "/api/books",
                files={"file": ("one.txt", payload, "text/plain")},
            )
            duplicate = await client.post(
                "/api/books",
                files={"file": ("copy.txt", payload, "text/plain")},
            )
            forced = await client.post(
                "/api/books",
                data={"force": "true"},
                files={"file": ("again.txt", payload, "text/plain")},
            )
    finally:
        app.dependency_overrides.clear()

    assert first.status_code == 202
    existing_id = first.json()["novel_id"]
    assert duplicate.status_code == 409
    detail = duplicate.json()["detail"]
    assert detail["code"] == "duplicate_book"
    assert detail["existing_novel_id"] == existing_id
    assert detail["message"] == "An identical book already exists"
    assert forced.status_code == 202
    forced_id = forced.json()["novel_id"]
    assert forced_id != existing_id
    async with sqlite_session_factory() as session:
        count = await session.scalar(select(func.count()).select_from(Novel))
        assert count == 2
    assert _stored_txt_names(tmp_path) == {f"{existing_id}.txt", f"{forced_id}.txt"}


@pytest.mark.asyncio
async def test_retry_is_rejected_while_a_job_is_already_in_flight(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def override_session() -> AsyncIterator[AsyncSession]:
        async with sqlite_session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    async with sqlite_session_factory.begin() as session:
        novel = Novel(
            title="Retry Me",
            source_filename="retry.txt",
            status=NovelStatus.FAILED,
            total_chapters=2,
            processed_chapters=1,
            error_message="stopped",
            processing_warnings=[],
        )
        session.add(novel)
        await session.flush()
        novel_id = novel.id
    source = tmp_path / f"{novel_id}.txt"
    source.write_text("Chapter 1\nAlready done.", encoding="utf-8")
    assert await get_job_gate().try_acquire(novel_id)

    app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(f"/api/books/{novel_id}/retry")
            status_response = await client.get(f"/api/books/{novel_id}/status")
    finally:
        app.dependency_overrides.clear()
        await get_job_gate().release(novel_id)

    assert response.status_code == 409
    assert response.json()["detail"] == "This book is already being processed"
    assert status_response.json()["status"] == "failed"
    assert status_response.json()["processed_chapters"] == 1
