from app.models import Chapter, Character, Event
from app.schemas.chapters import ChapterReference
from app.schemas.characters import CharacterReference, CharacterSummary
from app.schemas.events import EventDetail


def chapter_reference(chapter: Chapter) -> ChapterReference:
    return ChapterReference(
        id=chapter.id,
        chapter_number=chapter.chapter_number,
        title=chapter.title,
    )


def character_reference(character: Character) -> CharacterReference:
    return CharacterReference(
        id=character.id,
        canonical_name=character.canonical_name,
        narrative_scope=character.narrative_scope,
        narrative_work=character.narrative_work or None,
    )


def character_summary(character: Character, *, event_count: int) -> CharacterSummary:
    return CharacterSummary(
        id=character.id,
        novel_id=character.novel_id,
        canonical_name=character.canonical_name,
        description=character.description,
        aliases=sorted(alias.alias for alias in character.aliases),
        first_appearance=(
            chapter_reference(character.first_appearance)
            if character.first_appearance is not None
            else None
        ),
        event_count=event_count,
        narrative_scope=character.narrative_scope,
        narrative_work=character.narrative_work or None,
    )


def event_detail(event: Event) -> EventDetail:
    return EventDetail(
        id=event.id,
        novel_id=event.novel_id,
        title=event.title,
        description=event.description,
        importance=event.importance,
        evidence=event.evidence,
        source_start=event.source_start,
        source_end=event.source_end,
        chapter=chapter_reference(event.chapter),
        characters=sorted(
            (character_reference(character) for character in event.characters),
            key=lambda character: character.id,
        ),
        narrative_scope=event.narrative_scope,
        narrative_work=event.narrative_work or None,
    )
