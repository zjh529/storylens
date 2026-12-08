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
from app.models import Novel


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
