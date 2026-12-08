import asyncio
import inspect
import logging
from collections.abc import Sequence
from functools import partial
from pathlib import Path
from typing import Protocol

from app.core.config import settings
from app.db.session import async_session_factory
from app.models import Novel
from app.pipeline.persistence import (
    PipelinePersistenceError,
    SessionFactory,
    initialize_parsed_novel,
    load_chapter_synthesis_data,
    load_character_identities,
    load_recent_chapter_summaries,
    mark_novel_failed,
    mark_novel_ready,
    persist_book_synthesis,
    persist_chapter_extraction,
)
from app.pipeline.types import PlannedCharacter
from app.schemas.entity_resolution import CharacterIdentity, CharacterResolutionDecision
from app.schemas.extraction import ChapterExtraction, ExtractedCharacter
from app.services.book_parser import BookParseError, parse_book
from app.services.book_storage import stored_book_path
from app.services.entity_resolution import EntityResolutionService, normalize_character_name
from app.services.llm import LLMError, LLMService
from app.services.synthesis import deterministic_synthesis

logger = logging.getLogger(__name__)


class ProcessingLLM(Protocol):
    async def extract_chapter(
        self, *, chapter_number: int, chapter_title: str, raw_text: str
    ) -> ChapterExtraction: ...

    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> "CharacterResolutionDecision": ...


async def process_book(
    novel_id: int,
    source_path: Path | None = None,
    *,
    session_factory: SessionFactory = async_session_factory,
    llm_service: ProcessingLLM | None = None,
) -> None:
    """Run the V1 book pipeline and persist each chapter atomically."""
    owned_llm: LLMService | None = None
    try:
        title, author, source_filename = await _load_novel_source_metadata(
            session_factory, novel_id
        )
        resolved_source_path = source_path or stored_book_path(
            settings.upload_dir, novel_id, source_filename
        )
        logger.info("book parsing started novel_id=%d", novel_id)
        parsed = await asyncio.to_thread(
            partial(parse_book, resolved_source_path, title=title, author=author)
        )
        chapters = await initialize_parsed_novel(session_factory, novel_id, parsed)
        logger.info(
            "book parsing completed novel_id=%d chapters=%d detection=%s",
            novel_id,
            len(chapters),
            parsed.chapter_detection,
        )

        active_llm = llm_service
        if active_llm is None:
            owned_llm = LLMService.from_settings()
            active_llm = owned_llm
        resolver = EntityResolutionService(active_llm)
        recent_summaries = await load_recent_chapter_summaries(session_factory, novel_id)

        for chapter in chapters:
            identities = await load_character_identities(session_factory, novel_id)
            extraction = await _extract_with_context(
                active_llm,
                chapter_number=chapter.chapter_number,
                chapter_title=chapter.title,
                raw_text=chapter.raw_text,
                known_characters=identities,
                previous_summaries=recent_summaries,
            )
            extracted_characters = _collect_extracted_characters(extraction)
            plans = await _plan_character_resolutions(resolver, extracted_characters, identities)
            await persist_chapter_extraction(
                session_factory,
                novel_id=novel_id,
                chapter=chapter,
                extraction=extraction,
                character_plans=plans,
            )
            logger.info(
                "chapter processing completed novel_id=%d chapter_number=%d",
                novel_id,
                chapter.chapter_number,
            )
            recent_summaries = [*recent_summaries, extraction.summary][-3:]

        chapter_data = await load_chapter_synthesis_data(session_factory, novel_id)
        synthesis_method = getattr(active_llm, "synthesize_book", None)
        try:
            if callable(synthesis_method):
                synthesis = await synthesis_method(title=title, chapter_data=chapter_data)
            else:
                synthesis = deterministic_synthesis(title, chapter_data)
        except LLMError:
            logger.warning("book synthesis LLM failed; using deterministic fallback", exc_info=True)
            synthesis = deterministic_synthesis(title, chapter_data)
        await persist_book_synthesis(session_factory, novel_id, synthesis)
        await mark_novel_ready(session_factory, novel_id)
        logger.info("book processing completed novel_id=%d", novel_id)
    except Exception as exc:
        safe_error = _safe_error_message(exc)
        logger.exception(
            "book processing failed novel_id=%d error_type=%s detail=%s",
            novel_id,
            type(exc).__name__,
            str(exc),
        )
        try:
            await mark_novel_failed(session_factory, novel_id, safe_error)
        except Exception as status_exc:
            logger.error(
                "book failure status update failed novel_id=%d error_type=%s",
                novel_id,
                type(status_exc).__name__,
            )
    finally:
        if owned_llm is not None:
            await owned_llm.aclose()


async def _extract_with_context(
    active_llm: ProcessingLLM,
    *,
    chapter_number: int,
    chapter_title: str,
    raw_text: str,
    known_characters: Sequence[CharacterIdentity],
    previous_summaries: Sequence[str],
) -> ChapterExtraction:
    parameters = inspect.signature(active_llm.extract_chapter).parameters
    kwargs: dict[str, object] = {
        "chapter_number": chapter_number,
        "chapter_title": chapter_title,
        "raw_text": raw_text,
    }
    if "known_characters" in parameters:
        kwargs["known_characters"] = known_characters
    if "previous_summaries" in parameters:
        kwargs["previous_summaries"] = previous_summaries
    return await active_llm.extract_chapter(**kwargs)  # type: ignore[arg-type]


async def _load_novel_source_metadata(
    session_factory: SessionFactory, novel_id: int
) -> tuple[str, str | None, str]:
    async with session_factory() as session:
        novel = await session.get(Novel, novel_id)
        if novel is None:
            raise PipelinePersistenceError(f"Novel {novel_id} does not exist")
        return novel.title, novel.author, novel.source_filename


def _collect_extracted_characters(extraction: ChapterExtraction) -> list[ExtractedCharacter]:
    characters = list(extraction.characters)
    represented = {
        (
            character.narrative_scope.value,
            character.narrative_work or "",
            normalize_character_name(name),
        )
        for character in characters
        for name in [character.name, *character.aliases]
    }
    referenced_names = [
        *(
            (name, event.narrative_scope, event.narrative_work)
            for event in extraction.events
            for name in event.characters
        ),
        *(
            (relationship.source, relationship.narrative_scope, relationship.narrative_work)
            for relationship in extraction.relationships
        ),
        *(
            (relationship.target, relationship.narrative_scope, relationship.narrative_work)
            for relationship in extraction.relationships
        ),
    ]
    for name, scope, work in referenced_names:
        key = (scope.value, work or "", normalize_character_name(name))
        if key not in represented:
            characters.append(
                ExtractedCharacter(
                    name=name,
                    aliases=[],
                    description=None,
                    narrative_scope=scope,
                    narrative_work=work,
                )
            )
            represented.add(key)
    return characters


async def _plan_character_resolutions(
    resolver: EntityResolutionService,
    extracted_characters: Sequence[ExtractedCharacter],
    existing_identities: Sequence[CharacterIdentity],
) -> list[PlannedCharacter]:
    identities = list(existing_identities)
    next_temporary_id = max((identity.id for identity in identities), default=0) + 1
    plans: list[PlannedCharacter] = []

    for extracted in extracted_characters:
        resolution = await resolver.resolve(extracted, identities)
        if resolution.action == "create":
            resolution_id = next_temporary_id
            next_temporary_id += 1
            identities.append(
                CharacterIdentity(
                    id=resolution_id,
                    canonical_name=resolution.canonical_name,
                    aliases=resolution.aliases_to_add,
                    description=extracted.description,
                    narrative_scope=extracted.narrative_scope,
                    narrative_work=extracted.narrative_work,
                )
            )
        else:
            if resolution.matched_character_id is None:
                raise PipelinePersistenceError("Merge resolution is missing a character ID")
            resolution_id = resolution.matched_character_id
            identities = _update_identity(
                identities,
                resolution_id,
                resolution.canonical_name,
                resolution.aliases_to_add,
            )
        plans.append(
            PlannedCharacter(
                extracted=extracted,
                resolution=resolution,
                resolution_id=resolution_id,
            )
        )
    return plans


def _update_identity(
    identities: Sequence[CharacterIdentity],
    character_id: int,
    canonical_name: str,
    aliases: Sequence[str],
) -> list[CharacterIdentity]:
    updated: list[CharacterIdentity] = []
    found = False
    for identity in identities:
        if identity.id != character_id:
            updated.append(identity)
            continue
        found = True
        combined_aliases = _unique_aliases([*identity.aliases, *aliases])
        updated.append(
            identity.model_copy(
                update={"canonical_name": canonical_name, "aliases": combined_aliases}
            )
        )
    if not found:
        raise PipelinePersistenceError("Resolved character candidate no longer exists")
    return updated


def _unique_aliases(aliases: Sequence[str]) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    for alias in aliases:
        key = normalize_character_name(alias)
        if key and key not in seen:
            unique.append(alias)
            seen.add(key)
    return unique


def _safe_error_message(exc: Exception) -> str:
    if isinstance(exc, (BookParseError, LLMError, PipelinePersistenceError)):
        return str(exc)
    return f"Unexpected processing error ({type(exc).__name__})"
