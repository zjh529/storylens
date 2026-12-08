from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    StringConstraints,
    model_validator,
)

from app.models.enums import NarrativeScope, RelationshipType

ShortText = Annotated[
    StrictStr,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
]
LongText = Annotated[
    StrictStr,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=8_000),
]
EvidenceText = Annotated[
    StrictStr,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4_000),
]


class StrictExtractionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)


class NarrativeScopedExtraction(StrictExtractionModel):
    narrative_scope: NarrativeScope
    narrative_work: ShortText | None

    @model_validator(mode="after")
    def embedded_scope_requires_work(self) -> "NarrativeScopedExtraction":
        if self.narrative_scope is NarrativeScope.EMBEDDED and self.narrative_work is None:
            raise ValueError("embedded narrative items require narrative_work")
        if self.narrative_scope is not NarrativeScope.EMBEDDED and self.narrative_work is not None:
            raise ValueError("only embedded narrative items may set narrative_work")
        return self


class ExtractedNarrativeSegment(NarrativeScopedExtraction):
    summary: LongText


class ExtractedCharacter(NarrativeScopedExtraction):
    name: ShortText
    aliases: list[ShortText]
    description: LongText | None


class ExtractedEvent(NarrativeScopedExtraction):
    title: ShortText
    description: LongText
    characters: list[ShortText]
    importance: Annotated[StrictInt, Field(ge=1, le=5)]
    evidence: EvidenceText


class ExtractedRelationship(NarrativeScopedExtraction):
    source: ShortText
    target: ShortText
    relationship_type: RelationshipType
    description: LongText
    evidence: EvidenceText | None

    @model_validator(mode="after")
    def characters_must_differ(self) -> "ExtractedRelationship":
        if self.source.casefold() == self.target.casefold():
            raise ValueError("relationship source and target must differ")
        return self


class ChapterExtraction(StrictExtractionModel):
    summary: LongText
    narrative_segments: list[ExtractedNarrativeSegment]
    characters: list[ExtractedCharacter]
    events: list[ExtractedEvent]
    relationships: list[ExtractedRelationship]
