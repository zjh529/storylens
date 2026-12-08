from dataclasses import dataclass

from app.schemas.entity_resolution import EntityResolutionResult
from app.schemas.extraction import ExtractedCharacter


@dataclass(frozen=True, slots=True)
class ChapterWork:
    id: int
    chapter_number: int
    title: str
    raw_text: str


@dataclass(frozen=True, slots=True)
class PlannedCharacter:
    extracted: ExtractedCharacter
    resolution: EntityResolutionResult
    resolution_id: int
