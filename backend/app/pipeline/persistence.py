import logging
from collections.abc import Sequence
from typing import Protocol

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.models import (
    Chapter,
    Character,
    CharacterAlias,
    CharacterRelationship,
    Event,
    NarrativeScope,
    Novel,
    NovelStatus,
)
from app.pipeline.types import ChapterWork, PlannedCharacter
from app.schemas.book_parser import ParsedBook
from app.schemas.entity_resolution import CharacterIdentity
from app.schemas.extraction import ChapterExtraction
from app.schemas.synthesis import BookSynthesis
from app.schemas.usage import LLMUsage
from app.services.entity_resolution import normalize_character_name

SessionFactory = async_sessionmaker[AsyncSession]
logger = logging.getLogger(__name__)


class PipelinePersistenceError(RuntimeError):
    pass


async def initialize_parsed_novel(
    session_factory: SessionFactory, novel_id: int, parsed: ParsedBook
) -> list[ChapterWork]:
    async with session_factory.begin() as session:
        novel = await session.get(Novel, novel_id)
        if novel is None:
            raise PipelinePersistenceError(f"Novel {novel_id} does not exist")
        if novel.status is not NovelStatus.PROCESSING:
            raise PipelinePersistenceError(f"Novel {novel_id} is not processing")

        novel.title = parsed.title
        if parsed.author:
            novel.author = parsed.author
        novel.total_chapters = len(parsed.chapters)
        novel.error_message = None
        novel.chapter_detection = parsed.chapter_detection
        novel.processing_warnings = list(parsed.warnings)

        existing_chapters = list(
            (
                await session.scalars(
                    select(Chapter)
                    .where(Chapter.novel_id == novel_id)
                    .order_by(Chapter.chapter_number)
                )
            ).all()
        )
        if existing_chapters:
            if len(existing_chapters) != len(parsed.chapters):
                raise PipelinePersistenceError(
                    "Stored chapter count does not match the source book"
                )
            for stored, current in zip(existing_chapters, parsed.chapters, strict=True):
                if (
                    stored.chapter_number != current.chapter_number
                    or stored.title != current.title
                    or stored.raw_text != current.raw_text
                ):
                    raise PipelinePersistenceError(
                        "Stored chapters do not match the current source book"
                    )
            return [
                ChapterWork(
                    id=chapter.id,
                    chapter_number=chapter.chapter_number,
                    title=chapter.title,
                    raw_text=chapter.raw_text,
                )
                for chapter in existing_chapters
                if chapter.chapter_number > novel.processed_chapters
            ]

        novel.processed_chapters = 0
        chapters = [
            Chapter(
                novel_id=novel_id,
                chapter_number=parsed_chapter.chapter_number,
                title=parsed_chapter.title,
                raw_text=parsed_chapter.raw_text,
            )
            for parsed_chapter in parsed.chapters
        ]
        session.add_all(chapters)
        await session.flush()
        return [
            ChapterWork(
                id=chapter.id,
                chapter_number=chapter.chapter_number,
                title=chapter.title,
                raw_text=chapter.raw_text,
            )
            for chapter in chapters
        ]


async def load_character_identities(
    session_factory: SessionFactory, novel_id: int
) -> list[CharacterIdentity]:
    async with session_factory() as session:
        result = await session.scalars(
            select(Character)
            .where(Character.novel_id == novel_id)
            .options(selectinload(Character.aliases))
            .order_by(Character.id)
        )
        return [
            CharacterIdentity(
                id=character.id,
                canonical_name=character.canonical_name,
                aliases=[alias.alias for alias in character.aliases],
                description=character.description,
                narrative_scope=character.narrative_scope,
                narrative_work=character.narrative_work or None,
            )
            for character in result.unique().all()
        ]


async def persist_chapter_extraction(
    session_factory: SessionFactory,
    *,
    novel_id: int,
    chapter: ChapterWork,
    extraction: ChapterExtraction,
    character_plans: Sequence[PlannedCharacter],
    usage: LLMUsage | None = None,
) -> None:
    async with session_factory.begin() as session:
        novel = await session.scalar(select(Novel).where(Novel.id == novel_id).with_for_update())
        if novel is None or novel.status is not NovelStatus.PROCESSING:
            raise PipelinePersistenceError("Novel is unavailable for chapter persistence")
        stored_chapter = await session.get(Chapter, chapter.id)
        if stored_chapter is None or stored_chapter.novel_id != novel_id:
            raise PipelinePersistenceError("Chapter is unavailable for persistence")

        characters = await session.scalars(
            select(Character)
            .where(Character.novel_id == novel_id)
            .options(selectinload(Character.aliases))
        )
        character_by_resolution_id = {
            character.id: character for character in characters.unique().all()
        }
        reference_map: dict[tuple[str, str, str], Character] = {}

        for plan in character_plans:
            if plan.resolution.action == "create":
                character = Character(
                    novel_id=novel_id,
                    canonical_name=plan.resolution.canonical_name,
                    description=plan.extracted.description,
                    first_appearance_chapter_id=chapter.id,
                    aliases=[],
                    narrative_scope=plan.extracted.narrative_scope,
                    narrative_work=plan.extracted.narrative_work or "",
                )
                _add_aliases(character, plan.resolution.aliases_to_add)
                session.add(character)
                await session.flush()
                character_by_resolution_id[plan.resolution_id] = character
            else:
                matched_character = character_by_resolution_id.get(plan.resolution_id)
                if matched_character is None:
                    raise PipelinePersistenceError("Resolved character is not in this novel")
                character = matched_character
                character.canonical_name = plan.resolution.canonical_name
                if character.description is None and plan.extracted.description:
                    character.description = plan.extracted.description
                _add_aliases(character, plan.resolution.aliases_to_add)

            _register_reference(reference_map, plan.extracted.name, plan.extracted, character)

        # Register aliases only after every canonical name is present. This
        # makes a canonical name win over a short, potentially shared alias.
        for plan in character_plans:
            registered_character = character_by_resolution_id.get(plan.resolution_id)
            if registered_character is None:
                raise PipelinePersistenceError("Resolved character is not in this novel")
            for alias in plan.extracted.aliases:
                _register_reference(
                    reference_map, alias, plan.extracted, registered_character
                )

        stored_chapter.summary = extraction.summary
        stored_chapter.narrative_segments = [
            segment.model_dump(mode="json") for segment in extraction.narrative_segments
        ]
        recorded_usage = usage or LLMUsage()
        stored_chapter.llm_input_tokens = recorded_usage.input_tokens
        stored_chapter.llm_output_tokens = recorded_usage.output_tokens
        stored_chapter.llm_total_tokens = recorded_usage.total_tokens
        stored_chapter.llm_call_count = recorded_usage.call_count
        for extracted_event in extraction.events:
            source_start = stored_chapter.raw_text.find(extracted_event.evidence)
            if source_start < 0:
                raise PipelinePersistenceError("Event evidence is absent from chapter source")
            event = Event(
                novel_id=novel_id,
                chapter_id=chapter.id,
                title=extracted_event.title,
                description=extracted_event.description,
                narrative_scope=extracted_event.narrative_scope,
                narrative_work=extracted_event.narrative_work or "",
                importance=extracted_event.importance,
                evidence=extracted_event.evidence,
                source_start=source_start,
                source_end=source_start + len(extracted_event.evidence),
            )
            event.characters = _resolve_event_characters(
                extracted_event.characters, extracted_event, reference_map
            )
            session.add(event)

        for extracted_relationship in extraction.relationships:
            if (
                extracted_relationship.evidence is not None
                and extracted_relationship.evidence not in stored_chapter.raw_text
            ):
                raise PipelinePersistenceError(
                    "Relationship evidence is absent from chapter source"
                )
            source_character = _resolve_reference(
                extracted_relationship.source, extracted_relationship, reference_map
            )
            target_character = _resolve_reference(
                extracted_relationship.target, extracted_relationship, reference_map
            )
            if source_character.id == target_character.id:
                logger.warning(
                    "skipping collapsed self-relationship novel_id=%d chapter_id=%d "
                    "source=%s target=%s character_id=%d",
                    novel_id,
                    chapter.id,
                    extracted_relationship.source,
                    extracted_relationship.target,
                    source_character.id,
                )
                continue
            session.add(
                CharacterRelationship(
                    novel_id=novel_id,
                    source_character_id=source_character.id,
                    target_character_id=target_character.id,
                    relationship_type=extracted_relationship.relationship_type,
                    description=extracted_relationship.description,
                    narrative_scope=extracted_relationship.narrative_scope,
                    narrative_work=extracted_relationship.narrative_work or "",
                    chapter_id=chapter.id,
                    evidence=extracted_relationship.evidence,
                )
            )

        novel.processed_chapters += 1
        await session.flush()
        await _refresh_novel_usage(session, novel)


async def mark_novel_ready(session_factory: SessionFactory, novel_id: int) -> None:
    async with session_factory.begin() as session:
        novel = await session.scalar(select(Novel).where(Novel.id == novel_id).with_for_update())
        if novel is None:
            raise PipelinePersistenceError(f"Novel {novel_id} does not exist")
        if novel.processed_chapters != novel.total_chapters:
            raise PipelinePersistenceError("Novel progress is incomplete")
        novel.status = NovelStatus.READY
        novel.error_message = None


async def mark_novel_failed(
    session_factory: SessionFactory, novel_id: int, error_message: str
) -> None:
    async with session_factory.begin() as session:
        novel = await session.get(Novel, novel_id)
        if novel is None:
            return
        novel.status = NovelStatus.FAILED
        novel.error_message = error_message[:1_000]


INTERRUPTED_PROCESSING_ERROR = "服务中断，后台任务已停止，可从已完成的章节继续（可重试）"


async def fail_interrupted_processing(session_factory: SessionFactory) -> list[int]:
    """Mark novels left in ``processing`` by a previous server run as ``failed``.

    Book processing runs inside the API process, so when the application starts no
    background task can still be working on a novel. Any novel still marked
    ``processing`` is therefore stuck: it cannot be retried (retry requires
    ``failed``) or deleted. Marking it ``failed`` with a clear message unlocks both,
    while ``processed_chapters`` is preserved so ``/retry`` resumes where it stopped.
    """
    async with session_factory.begin() as session:
        novels = list(
            (
                await session.scalars(
                    select(Novel)
                    .where(Novel.status == NovelStatus.PROCESSING)
                    .order_by(Novel.id)
                    .with_for_update()
                )
            ).all()
        )
        for novel in novels:
            novel.status = NovelStatus.FAILED
            novel.error_message = INTERRUPTED_PROCESSING_ERROR
        return [novel.id for novel in novels]


def _add_aliases(character: Character, aliases: Sequence[str]) -> None:
    existing_keys = {
        normalize_character_name(character.canonical_name),
        *(normalize_character_name(alias.alias) for alias in character.aliases),
    }
    for alias in aliases:
        key = normalize_character_name(alias)
        if key and key not in existing_keys:
            character.aliases.append(CharacterAlias(alias=alias))
            existing_keys.add(key)


class NarrativeScoped(Protocol):
    narrative_scope: NarrativeScope
    narrative_work: str | None


def _scope_key(item: NarrativeScoped) -> tuple[str, str]:
    scope = item.narrative_scope
    work = item.narrative_work or ""
    return scope.value, work


def _register_reference(
    references: dict[tuple[str, str, str], Character],
    name: str,
    scoped_item: NarrativeScoped,
    character: Character,
) -> None:
    scope, work = _scope_key(scoped_item)
    key = (scope, work, normalize_character_name(name))
    existing = references.get(key)
    if existing is not None and existing is not character:
        # A model may reuse a short title (for example, a kinship term) as an
        # alias for more than one character in the same chapter. Keep the first
        # deterministic binding so one ambiguous alias cannot abort the book;
        # each character's canonical name is registered before its aliases are
        # resolved by the event/relationship references.
        logger.warning(
            "ambiguous chapter character reference; retaining first binding "
            "scope=%s work=%s name=%s existing_id=%d incoming_id=%d",
            scope,
            work or "-",
            name,
            existing.id,
            character.id,
        )
        return
    references[key] = character


def _resolve_reference(
    name: str,
    scoped_item: NarrativeScoped,
    references: dict[tuple[str, str, str], Character],
) -> Character:
    scope, work = _scope_key(scoped_item)
    character = references.get((scope, work, normalize_character_name(name)))
    if character is None:
        raise PipelinePersistenceError("Extracted data references an unresolved character")
    return character


def _resolve_event_characters(
    names: Sequence[str],
    scoped_item: NarrativeScoped,
    references: dict[tuple[str, str, str], Character],
) -> list[Character]:
    resolved: list[Character] = []
    seen_ids: set[int] = set()
    for name in names:
        character = _resolve_reference(name, scoped_item, references)
        if character.id not in seen_ids:
            seen_ids.add(character.id)
            resolved.append(character)
    return resolved


async def load_recent_chapter_summaries(
    session_factory: SessionFactory, novel_id: int, *, limit: int = 3
) -> list[str]:
    async with session_factory() as session:
        chapters = list(
            (
                await session.scalars(
                    select(Chapter)
                    .where(Chapter.novel_id == novel_id, Chapter.summary.is_not(None))
                    .order_by(Chapter.chapter_number.desc())
                    .limit(limit)
                )
            ).all()
        )
        return [chapter.summary for chapter in reversed(chapters) if chapter.summary]


async def load_chapter_synthesis_data(
    session_factory: SessionFactory, novel_id: int
) -> list[dict[str, object]]:
    async with session_factory() as session:
        chapters = list(
            (
                await session.scalars(
                    select(Chapter)
                    .where(Chapter.novel_id == novel_id)
                    .order_by(Chapter.chapter_number)
                )
            ).all()
        )
        return [
            {
                "chapter_number": chapter.chapter_number,
                "title": chapter.title,
                "summary": chapter.summary,
                "narrative_segments": chapter.narrative_segments or [],
            }
            for chapter in chapters
        ]


async def persist_book_synthesis(
    session_factory: SessionFactory,
    novel_id: int,
    synthesis: BookSynthesis,
    usage: LLMUsage | None = None,
) -> None:
    async with session_factory.begin() as session:
        novel = await session.get(Novel, novel_id)
        if novel is None or novel.status is not NovelStatus.PROCESSING:
            raise PipelinePersistenceError("Novel is unavailable for synthesis persistence")
        novel.generated_summary = synthesis.overview
        novel.narrative_structure = synthesis.model_dump(mode="json")
        recorded_usage = usage or LLMUsage()
        novel.llm_synthesis_input_tokens = recorded_usage.input_tokens
        novel.llm_synthesis_output_tokens = recorded_usage.output_tokens
        novel.llm_synthesis_total_tokens = recorded_usage.total_tokens
        novel.llm_synthesis_call_count = recorded_usage.call_count
        await _refresh_novel_usage(session, novel)


async def record_unassigned_usage(
    session_factory: SessionFactory, novel_id: int, usage: LLMUsage
) -> None:
    """Keep tokens from a chapter attempt that did not commit.

    Retry recomputes the book rollup from stored chapters, so these calls are
    kept aside and added back instead of being dropped or counted twice.
    """
    if (
        usage.call_count == 0
        and usage.input_tokens == 0
        and usage.output_tokens == 0
        and usage.total_tokens == 0
    ):
        return
    async with session_factory.begin() as session:
        novel = await session.get(Novel, novel_id)
        if novel is None:
            return
        novel.llm_overhead_input_tokens += usage.input_tokens
        novel.llm_overhead_output_tokens += usage.output_tokens
        novel.llm_overhead_total_tokens += usage.total_tokens
        novel.llm_overhead_call_count += usage.call_count
        await _refresh_novel_usage(session, novel)


async def _refresh_novel_usage(session: AsyncSession, novel: Novel) -> None:
    totals = (
        await session.execute(
            select(
                func.coalesce(func.sum(Chapter.llm_input_tokens), 0),
                func.coalesce(func.sum(Chapter.llm_output_tokens), 0),
                func.coalesce(func.sum(Chapter.llm_total_tokens), 0),
                func.coalesce(func.sum(Chapter.llm_call_count), 0),
            ).where(Chapter.novel_id == novel.id)
        )
    ).one()
    novel.llm_input_tokens = int(totals[0]) + novel.llm_synthesis_input_tokens + (
        novel.llm_overhead_input_tokens
    )
    novel.llm_output_tokens = int(totals[1]) + novel.llm_synthesis_output_tokens + (
        novel.llm_overhead_output_tokens
    )
    novel.llm_total_tokens = int(totals[2]) + novel.llm_synthesis_total_tokens + (
        novel.llm_overhead_total_tokens
    )
    novel.llm_call_count = int(totals[3]) + novel.llm_synthesis_call_count + (
        novel.llm_overhead_call_count
    )


async def reset_novel_extraction(session: AsyncSession, novel: Novel) -> None:
    if novel.status is NovelStatus.PROCESSING:
        raise PipelinePersistenceError("A processing book cannot be reset")
    await session.execute(delete(Event).where(Event.novel_id == novel.id))
    await session.execute(
        delete(CharacterRelationship).where(CharacterRelationship.novel_id == novel.id)
    )
    await session.execute(delete(Character).where(Character.novel_id == novel.id))
    chapters = list(
        (await session.scalars(select(Chapter).where(Chapter.novel_id == novel.id))).all()
    )
    for chapter in chapters:
        chapter.summary = None
        chapter.narrative_segments = []
        chapter.llm_input_tokens = 0
        chapter.llm_output_tokens = 0
        chapter.llm_total_tokens = 0
        chapter.llm_call_count = 0
    novel.processed_chapters = 0
    novel.generated_summary = None
    novel.narrative_structure = {}
    novel.error_message = None
    novel.llm_input_tokens = 0
    novel.llm_output_tokens = 0
    novel.llm_total_tokens = 0
    novel.llm_call_count = 0
    novel.llm_synthesis_input_tokens = 0
    novel.llm_synthesis_output_tokens = 0
    novel.llm_synthesis_total_tokens = 0
    novel.llm_synthesis_call_count = 0
    novel.llm_overhead_input_tokens = 0
    novel.llm_overhead_output_tokens = 0
    novel.llm_overhead_total_tokens = 0
    novel.llm_overhead_call_count = 0
    novel.status = NovelStatus.PROCESSING
