from pydantic import BaseModel

from app.models.enums import NarrativeScope
from app.schemas.chapters import ChapterReference


class CharacterReference(BaseModel):
    id: int
    canonical_name: str
    narrative_scope: NarrativeScope
    narrative_work: str | None


class CharacterSummary(CharacterReference):
    novel_id: int
    description: str | None
    aliases: list[str]
    first_appearance: ChapterReference | None
    event_count: int


class CharacterListResponse(BaseModel):
    items: list[CharacterSummary]
    total: int


class CharacterDetail(CharacterSummary):
    relationship_count: int
