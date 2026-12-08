from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.models import (
    Chapter,
    Character,
    CharacterRelationship,
    Event,
    NarrativeScope,
    Novel,
    NovelStatus,
    RelationshipType,
)
from app.pipeline.process_book import process_book
from app.schemas.entity_resolution import CharacterIdentity, CharacterResolutionDecision
from app.schemas.extraction import (
    ChapterExtraction,
    ExtractedCharacter,
    ExtractedEvent,
    ExtractedNarrativeSegment,
    ExtractedRelationship,
)
from app.schemas.usage import LLMUsage
from app.services.llm import LLMRequestError


class TwoChapterLLM:
    async def extract_chapter(
        self, *, chapter_number: int, chapter_title: str, raw_text: str
    ) -> ChapterExtraction:
        if chapter_number == 1:
            return ChapterExtraction(
                summary="Aureliano arrives with Úrsula.",
                narrative_segments=[
                    ExtractedNarrativeSegment(
                        narrative_scope=NarrativeScope.FRAME,
                        narrative_work=None,
                        summary="Aureliano arrives with Úrsula.",
                    )
                ],
                characters=[
                    ExtractedCharacter(
                        name="Aureliano",
                        aliases=[],
                        description="A young man.",
                        narrative_scope=NarrativeScope.FRAME,
                        narrative_work=None,
                    ),
                    ExtractedCharacter(
                        name="Úrsula",
                        aliases=[],
                        description=None,
                        narrative_scope=NarrativeScope.FRAME,
                        narrative_work=None,
                    ),
                ],
                events=[
                    ExtractedEvent(
                        title="Arrival",
                        description="Aureliano arrives with Úrsula.",
                        characters=["Aureliano", "Úrsula"],
                        importance=4,
                        evidence="Aureliano arrived with Úrsula.",
                        narrative_scope=NarrativeScope.FRAME,
                        narrative_work=None,
                    )
                ],
                relationships=[
                    ExtractedRelationship(
                        source="Aureliano",
                        target="Úrsula",
                        relationship_type=RelationshipType.FAMILY,
                        description="They are family.",
                        evidence="Aureliano arrived with Úrsula.",
                        narrative_scope=NarrativeScope.FRAME,
                        narrative_work=None,
                    )
                ],
            )
        return ChapterExtraction(
            summary="Colonel Aureliano speaks to Úrsula.",
            narrative_segments=[
                ExtractedNarrativeSegment(
                    narrative_scope=NarrativeScope.FRAME,
                    narrative_work=None,
                    summary="Colonel Aureliano speaks to Úrsula.",
                )
            ],
            characters=[
                ExtractedCharacter(
                    name="Colonel Aureliano",
                    aliases=[],
                    description=None,
                    narrative_scope=NarrativeScope.FRAME,
                    narrative_work=None,
                ),
                ExtractedCharacter(
                    name="Úrsula",
                    aliases=[],
                    description=None,
                    narrative_scope=NarrativeScope.FRAME,
                    narrative_work=None,
                ),
            ],
            events=[
                ExtractedEvent(
                    title="Conversation",
                    description="Colonel Aureliano speaks to Úrsula.",
                    characters=["Colonel Aureliano", "Úrsula"],
                    importance=3,
                    evidence="Colonel Aureliano spoke to Úrsula.",
                    narrative_scope=NarrativeScope.FRAME,
                    narrative_work=None,
                )
            ],
            relationships=[],
        )

    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> CharacterResolutionDecision:
        return CharacterResolutionDecision(
            action="create",
            character_id=None,
            confidence=1.0,
            reason="No ambiguous match.",
        )


class FailingSecondChapterLLM(TwoChapterLLM):
    async def extract_chapter(
        self, *, chapter_number: int, chapter_title: str, raw_text: str
    ) -> ChapterExtraction:
        if chapter_number == 2:
            raise LLMRequestError("simulated provider failure", retryable=False)
        return await super().extract_chapter(
            chapter_number=chapter_number,
            chapter_title=chapter_title,
            raw_text=raw_text,
        )


async def create_processing_novel(factory: async_sessionmaker[AsyncSession], filename: str) -> int:
    async with factory.begin() as session:
        novel = Novel(
            title="Short Novel",
            source_filename=filename,
            status=NovelStatus.PROCESSING,
            total_chapters=0,
            processed_chapters=0,
            processing_warnings=[],
        )
        session.add(novel)
        await session.flush()
        return novel.id


def write_short_novel(path: Path) -> None:
    path.write_text(
        "Chapter 1 Arrival\nAureliano arrived with Úrsula.\n"
        "Chapter 2 Conversation\nColonel Aureliano spoke to Úrsula.",
        encoding="utf-8",
    )


@pytest.mark.asyncio
async def test_full_pipeline_persists_progress_entities_events_and_evidence(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    source = tmp_path / "short.txt"
    write_short_novel(source)
    novel_id = await create_processing_novel(sqlite_session_factory, source.name)

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=TwoChapterLLM(),
    )

    async with sqlite_session_factory() as session:
        novel = await session.get(Novel, novel_id)
        assert novel is not None
        assert novel.status is NovelStatus.READY
        assert novel.total_chapters == 2
        assert novel.processed_chapters == 2
        assert novel.chapter_detection == "heading"
        assert novel.processing_warnings == []

        chapters = (
            await session.scalars(
                select(Chapter).where(Chapter.novel_id == novel_id).order_by(Chapter.chapter_number)
            )
        ).all()
        assert [chapter.summary for chapter in chapters] == [
            "Aureliano arrives with Úrsula.",
            "Colonel Aureliano speaks to Úrsula.",
        ]

        characters = (
            (
                await session.scalars(
                    select(Character)
                    .where(Character.novel_id == novel_id)
                    .options(selectinload(Character.aliases))
                    .order_by(Character.id)
                )
            )
            .unique()
            .all()
        )
        assert [character.canonical_name for character in characters] == [
            "Aureliano",
            "Úrsula",
        ]
        assert [alias.alias for alias in characters[0].aliases] == ["Colonel Aureliano"]

        events = (
            (
                await session.scalars(
                    select(Event)
                    .where(Event.novel_id == novel_id)
                    .options(selectinload(Event.characters), selectinload(Event.chapter))
                    .order_by(Event.chapter_id)
                )
            )
            .unique()
            .all()
        )
        assert len(events) == 2
        assert {character.canonical_name for character in events[1].characters} == {
            "Aureliano",
            "Úrsula",
        }
        for event in events:
            assert event.source_start is not None
            assert event.source_end is not None
            assert event.chapter.raw_text[event.source_start : event.source_end] == event.evidence

        relationships = (
            await session.scalars(
                select(CharacterRelationship).where(CharacterRelationship.novel_id == novel_id)
            )
        ).all()
        assert len(relationships) == 1
        assert relationships[0].source_character_id == characters[0].id
        assert relationships[0].target_character_id == characters[1].id


@pytest.mark.asyncio
async def test_failed_chapter_rolls_back_that_chapter_and_records_progress(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    source = tmp_path / "short.txt"
    write_short_novel(source)
    novel_id = await create_processing_novel(sqlite_session_factory, source.name)

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=FailingSecondChapterLLM(),
    )

    async with sqlite_session_factory() as session:
        novel = await session.get(Novel, novel_id)
        assert novel is not None
        assert novel.status is NovelStatus.FAILED
        assert novel.total_chapters == 2
        assert novel.processed_chapters == 1
        assert novel.error_message == "simulated provider failure"

        events = (await session.scalars(select(Event).where(Event.novel_id == novel_id))).all()
        assert len(events) == 1
        second_chapter = await session.scalar(
            select(Chapter).where(
                Chapter.novel_id == novel_id,
                Chapter.chapter_number == 2,
            )
        )
        assert second_chapter is not None
        assert second_chapter.summary is None


@pytest.mark.asyncio
async def test_failed_book_resumes_without_reprocessing_completed_chapters(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    source = tmp_path / "short.txt"
    write_short_novel(source)
    novel_id = await create_processing_novel(sqlite_session_factory, source.name)

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=FailingSecondChapterLLM(),
    )
    async with sqlite_session_factory.begin() as session:
        novel = await session.get(Novel, novel_id)
        assert novel is not None
        novel.status = NovelStatus.PROCESSING
        chapter_ids_before = list(
            await session.scalars(
                select(Chapter.id)
                .where(Chapter.novel_id == novel_id)
                .order_by(Chapter.chapter_number)
            )
        )

    resumed_chapters: list[int] = []

    class ResumedLLM(TwoChapterLLM):
        async def extract_chapter(
            self, *, chapter_number: int, chapter_title: str, raw_text: str
        ) -> ChapterExtraction:
            resumed_chapters.append(chapter_number)
            return await super().extract_chapter(
                chapter_number=chapter_number,
                chapter_title=chapter_title,
                raw_text=raw_text,
            )

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=ResumedLLM(),
    )

    async with sqlite_session_factory() as session:
        novel = await session.get(Novel, novel_id)
        assert novel is not None
        assert novel.status is NovelStatus.READY
        assert novel.processed_chapters == 2
        chapter_ids_after = list(
            await session.scalars(
                select(Chapter.id)
                .where(Chapter.novel_id == novel_id)
                .order_by(Chapter.chapter_number)
            )
        )
        events = list(
            await session.scalars(
                select(Event).where(Event.novel_id == novel_id).order_by(Event.chapter_id)
            )
        )

    assert resumed_chapters == [2]
    assert chapter_ids_after == chapter_ids_before
    assert len(events) == 2


class UsageTrackingLLM(TwoChapterLLM):
    def __init__(self, *, fail_second: bool = False) -> None:
        self.fail_second = fail_second
        self.pending = LLMUsage()

    async def extract_chapter(
        self, *, chapter_number: int, chapter_title: str, raw_text: str
    ) -> ChapterExtraction:
        if self.fail_second and chapter_number == 2:
            self.pending = LLMUsage(
                input_tokens=3, output_tokens=1, total_tokens=4, call_count=1
            )
            raise LLMRequestError("simulated provider failure", retryable=False)
        result = await super().extract_chapter(
            chapter_number=chapter_number,
            chapter_title=chapter_title,
            raw_text=raw_text,
        )
        self.pending = LLMUsage(
            input_tokens=chapter_number,
            output_tokens=1,
            total_tokens=chapter_number + 1,
            call_count=1,
        )
        return result

    def take_usage(self) -> LLMUsage:
        usage = self.pending
        self.pending = LLMUsage()
        return usage


@pytest.mark.asyncio
async def test_chapter_usage_rolls_up_onto_the_book(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    source = tmp_path / "short.txt"
    write_short_novel(source)
    novel_id = await create_processing_novel(sqlite_session_factory, source.name)

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=UsageTrackingLLM(),
    )

    async with sqlite_session_factory() as session:
        novel = await session.get(Novel, novel_id)
        chapters = list(
            (
                await session.scalars(
                    select(Chapter)
                    .where(Chapter.novel_id == novel_id)
                    .order_by(Chapter.chapter_number)
                )
            ).all()
        )

    assert novel is not None
    assert [chapter.llm_input_tokens for chapter in chapters] == [1, 2]
    assert [chapter.llm_call_count for chapter in chapters] == [1, 1]
    assert novel.llm_input_tokens == 3
    assert novel.llm_output_tokens == 2
    assert novel.llm_total_tokens == 5
    assert novel.llm_call_count == 2


@pytest.mark.asyncio
async def test_failed_chapter_usage_is_kept_as_overhead(
    tmp_path: Path,
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    source = tmp_path / "short.txt"
    write_short_novel(source)
    novel_id = await create_processing_novel(sqlite_session_factory, source.name)

    await process_book(
        novel_id,
        source,
        session_factory=sqlite_session_factory,
        llm_service=UsageTrackingLLM(fail_second=True),
    )

    async with sqlite_session_factory() as session:
        novel = await session.get(Novel, novel_id)
        chapters = list(
            (
                await session.scalars(
                    select(Chapter)
                    .where(Chapter.novel_id == novel_id)
                    .order_by(Chapter.chapter_number)
                )
            ).all()
        )

    assert novel is not None
    assert novel.status is NovelStatus.FAILED
    assert chapters[0].llm_total_tokens == 2
    assert chapters[1].llm_call_count == 0
    assert novel.llm_overhead_input_tokens == 3
    assert novel.llm_overhead_call_count == 1
    assert novel.llm_input_tokens == 4
    assert novel.llm_call_count == 2
