from pydantic import BaseModel

from app.models.enums import NarrativeScope
from app.schemas.chapters import ChapterReference
from app.schemas.characters import CharacterReference, CharacterSummary


class EventDetail(BaseModel):
    id: int
    novel_id: int
    title: str
    description: str
    importance: int
    evidence: str
    source_start: int | None
    source_end: int | None
    chapter: ChapterReference
    characters: list[CharacterReference]
    narrative_scope: NarrativeScope
    narrative_work: str | None


class EventListResponse(BaseModel):
    items: list[EventDetail]
    total: int


class CharacterTimelineResponse(BaseModel):
    character: CharacterSummary
    events: list[EventDetail]
