from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.db.session import get_session
from app.main import app
from app.models import (
    Chapter,
    Character,
    CharacterAlias,
    CharacterRelationship,
    Event,
    Novel,
    NovelStatus,
    RelationshipType,
)


@dataclass(frozen=True)
class QueryApiData:
    book_id: int
    processing_book_id: int
    other_book_id: int
    chapter_one_id: int
    chapter_two_id: int
    other_chapter_id: int
    alice_id: int
    bob_id: int
    other_character_id: int
    first_event_id: int
    source_path: Path


@pytest_asyncio.fixture
async def query_api(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[tuple[httpx.AsyncClient, QueryApiData]]:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    async with sqlite_session_factory.begin() as session:
        book = Novel(
            title="Test Story",
            author="Test Author",
            description="A test story.",
            source_filename="story.txt",
            status=NovelStatus.READY,
            total_chapters=2,
            processed_chapters=2,
            chapter_detection="heading",
            processing_warnings=["fixture warning"],
            llm_input_tokens=11,
            llm_output_tokens=7,
            llm_total_tokens=18,
            llm_call_count=3,
        )
        processing_book = Novel(
            title="Still Processing",
            source_filename="processing.txt",
            status=NovelStatus.PROCESSING,
            processing_warnings=[],
        )
        other_book = Novel(
            title="Other Story",
            source_filename="other.txt",
            status=NovelStatus.READY,
            total_chapters=1,
            processed_chapters=1,
            processing_warnings=[],
        )
        session.add_all([book, processing_book, other_book])
        await session.flush()

        chapter_two = Chapter(
            novel_id=book.id,
            chapter_number=2,
            title="Second",
            summary="Second summary",
            raw_text="Bob answered Alice at the gate.",
        )
        chapter_one = Chapter(
            novel_id=book.id,
            chapter_number=1,
            title="First",
            summary="First summary",
            raw_text="Alice arrived before dawn.",
            llm_input_tokens=11,
            llm_output_tokens=4,
            llm_total_tokens=15,
            llm_call_count=1,
        )
        other_chapter = Chapter(
            novel_id=other_book.id,
            chapter_number=1,
            title="Elsewhere",
            summary="Other summary",
            raw_text="Outsider waited.",
        )
        session.add_all([chapter_two, chapter_one, other_chapter])
        await session.flush()

        alice = Character(
            novel_id=book.id,
            canonical_name="Alice",
            description="The protagonist.",
            first_appearance_chapter_id=chapter_one.id,
            aliases=[CharacterAlias(alias="Al")],
        )
        bob = Character(
            novel_id=book.id,
            canonical_name="Bob",
            description="Alice's friend.",
            first_appearance_chapter_id=chapter_two.id,
            aliases=[],
        )
        observer = Character(
            novel_id=book.id,
            canonical_name="Observer",
            description=None,
            first_appearance_chapter_id=None,
            aliases=[],
        )
        outsider = Character(
            novel_id=other_book.id,
            canonical_name="Outsider",
            description=None,
            first_appearance_chapter_id=other_chapter.id,
            aliases=[],
        )
        session.add_all([alice, bob, observer, outsider])
        await session.flush()

        second_event = Event(
            novel_id=book.id,
            chapter_id=chapter_two.id,
            title="Answer",
            description="Bob answers Alice.",
            importance=3,
            evidence="Bob answered Alice",
            source_start=0,
            source_end=18,
            characters=[alice, bob],
        )
        first_event = Event(
            novel_id=book.id,
            chapter_id=chapter_one.id,
            title="Arrival",
            description="Alice arrives.",
            importance=5,
            evidence="Alice arrived",
            source_start=0,
            source_end=13,
            characters=[alice],
        )
        relationship = CharacterRelationship(
            novel_id=book.id,
            source_character_id=alice.id,
            target_character_id=bob.id,
            relationship_type=RelationshipType.FRIEND,
            description="Alice and Bob are friends.",
            chapter_id=chapter_two.id,
            evidence="Bob answered Alice",
        )
        session.add_all([second_event, first_event, relationship])
        await session.flush()

        data = QueryApiData(
            book_id=book.id,
            processing_book_id=processing_book.id,
            other_book_id=other_book.id,
            chapter_one_id=chapter_one.id,
            chapter_two_id=chapter_two.id,
            other_chapter_id=other_chapter.id,
            alice_id=alice.id,
            bob_id=bob.id,
            other_character_id=outsider.id,
            first_event_id=first_event.id,
            source_path=tmp_path / f"{book.id}.txt",
        )

    data.source_path.write_text("source", encoding="utf-8")

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with sqlite_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, data
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_books_and_chapters_are_typed_and_ordered(
    query_api: tuple[httpx.AsyncClient, QueryApiData],
) -> None:
    client, data = query_api

    books = (await client.get("/api/books")).json()
    assert books["total"] == 3
    assert {book["id"] for book in books["items"]} == {
        data.book_id,
        data.processing_book_id,
        data.other_book_id,
    }

    detail = await client.get(f"/api/books/{data.book_id}")
    assert detail.status_code == 200
    assert detail.json()["chapter_detection"] == "heading"
    assert detail.json()["processing_warnings"] == ["fixture warning"]
    assert detail.json()["llm_usage"] == {
        "input_tokens": 11,
        "output_tokens": 7,
        "total_tokens": 18,
        "call_count": 3,
    }

    chapters = (await client.get(f"/api/books/{data.book_id}/chapters")).json()
    assert [chapter["chapter_number"] for chapter in chapters["items"]] == [1, 2]
    assert [chapter["event_count"] for chapter in chapters["items"]] == [1, 1]
    assert all("raw_text" not in chapter for chapter in chapters["items"])

    chapter = await client.get(f"/api/chapters/{data.chapter_one_id}")
    assert chapter.json()["raw_text"] == "Alice arrived before dawn."
    assert chapter.json()["llm_usage"] == {
        "input_tokens": 11,
        "output_tokens": 4,
        "total_tokens": 15,
        "call_count": 1,
    }
    assert (await client.get("/api/chapters/999999")).status_code == 404
    assert (await client.get("/api/books/999999/chapters")).status_code == 404


@pytest.mark.asyncio
async def test_character_detail_and_timeline_follow_story_order(
    query_api: tuple[httpx.AsyncClient, QueryApiData],
) -> None:
    client, data = query_api

    characters = (await client.get(f"/api/books/{data.book_id}/characters")).json()
    assert [character["canonical_name"] for character in characters["items"]] == [
        "Alice",
        "Bob",
        "Observer",
    ]
    assert characters["items"][0]["aliases"] == ["Al"]
    assert characters["items"][0]["event_count"] == 2

    detail = (await client.get(f"/api/characters/{data.alice_id}")).json()
    assert detail["first_appearance"]["chapter_number"] == 1
    assert detail["relationship_count"] == 1

    timeline = (await client.get(f"/api/characters/{data.alice_id}/timeline")).json()
    assert timeline["character"]["event_count"] == 2
    assert [event["chapter"]["chapter_number"] for event in timeline["events"]] == [1, 2]
    assert [event["title"] for event in timeline["events"]] == ["Arrival", "Answer"]
    assert (await client.get("/api/characters/999999")).status_code == 404


@pytest.mark.asyncio
async def test_event_filters_validate_book_boundaries_and_preserve_evidence(
    query_api: tuple[httpx.AsyncClient, QueryApiData],
) -> None:
    client, data = query_api

    events = (await client.get(f"/api/books/{data.book_id}/events")).json()
    assert [event["title"] for event in events["items"]] == ["Arrival", "Answer"]

    by_character = (
        await client.get(
            f"/api/books/{data.book_id}/events",
            params={"character_id": data.bob_id},
        )
    ).json()
    assert [event["title"] for event in by_character["items"]] == ["Answer"]

    combined = (
        await client.get(
            f"/api/books/{data.book_id}/events",
            params={"chapter_id": data.chapter_one_id, "importance": 5},
        )
    ).json()
    assert combined["total"] == 1
    assert combined["items"][0]["evidence"] == "Alice arrived"
    assert combined["items"][0]["source_start"] == 0
    assert combined["items"][0]["source_end"] == 13

    event = (await client.get(f"/api/events/{data.first_event_id}")).json()
    assert event["chapter"]["id"] == data.chapter_one_id
    assert event["characters"] == [
        {
            "id": data.alice_id,
            "canonical_name": "Alice",
            "narrative_scope": "frame",
            "narrative_work": None,
        }
    ]

    wrong_character = await client.get(
        f"/api/books/{data.book_id}/events",
        params={"character_id": data.other_character_id},
    )
    wrong_chapter = await client.get(
        f"/api/books/{data.book_id}/events",
        params={"chapter_id": data.other_chapter_id},
    )
    invalid_importance = await client.get(
        f"/api/books/{data.book_id}/events", params={"importance": 6}
    )
    assert wrong_character.status_code == 404
    assert wrong_chapter.status_code == 404
    assert invalid_importance.status_code == 422


@pytest.mark.asyncio
async def test_relationship_graph_includes_isolated_nodes(
    query_api: tuple[httpx.AsyncClient, QueryApiData],
) -> None:
    client, data = query_api

    graph = (await client.get(f"/api/books/{data.book_id}/relationships")).json()
    assert [node["label"] for node in graph["nodes"]] == ["Alice", "Bob", "Observer"]
    assert len(graph["edges"]) == 1
    assert graph["edges"][0] == {
        "id": graph["edges"][0]["id"],
        "source": data.alice_id,
        "target": data.bob_id,
        "relationship_type": "friend",
        "description": "Alice and Bob are friends.",
        "chapter": {
            "id": data.chapter_two_id,
            "chapter_number": 2,
            "title": "Second",
        },
        "evidence": "Bob answered Alice",
        "source_start": 0,
        "source_end": 18,
        "narrative_scope": "frame",
        "narrative_work": None,
    }
    assert (await client.get("/api/books/999999/relationships")).status_code == 404


@pytest.mark.asyncio
async def test_delete_book_removes_ready_source_but_rejects_processing_book(
    query_api: tuple[httpx.AsyncClient, QueryApiData],
) -> None:
    client, data = query_api
    assert data.source_path.exists()

    processing = await client.delete(f"/api/books/{data.processing_book_id}")
    assert processing.status_code == 409

    deleted = await client.delete(f"/api/books/{data.book_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert not data.source_path.exists()
    assert (await client.get(f"/api/books/{data.book_id}")).status_code == 404
    assert (await client.delete("/api/books/999999")).status_code == 404
