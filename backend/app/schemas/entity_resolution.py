from typing import Annotated, Literal

from pydantic import Field, StrictInt, model_validator

from app.models.enums import NarrativeScope
from app.schemas.extraction import LongText, ShortText, StrictExtractionModel

ResolutionAction = Literal["merge", "create"]
ResolutionMethod = Literal["exact", "alias", "heuristic", "llm", "new"]


class CharacterIdentity(StrictExtractionModel):
    id: Annotated[StrictInt, Field(gt=0)]
    canonical_name: ShortText
    aliases: list[ShortText]
    description: LongText | None
    narrative_scope: NarrativeScope
    narrative_work: ShortText | None


class CharacterResolutionDecision(StrictExtractionModel):
    action: ResolutionAction
    character_id: StrictInt | None
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)]
    reason: LongText

    @model_validator(mode="after")
    def character_id_matches_action(self) -> "CharacterResolutionDecision":
        if self.action == "merge" and self.character_id is None:
            raise ValueError("merge decisions require character_id")
        if self.action == "create" and self.character_id is not None:
            raise ValueError("create decisions require a null character_id")
        return self


class CharacterResolutionBatchItem(StrictExtractionModel):
    index: Annotated[StrictInt, Field(ge=0)]
    action: ResolutionAction
    character_id: StrictInt | None
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)]
    reason: LongText

    @model_validator(mode="after")
    def character_id_matches_action(self) -> "CharacterResolutionBatchItem":
        if self.action == "merge" and self.character_id is None:
            raise ValueError("merge decisions require character_id")
        if self.action == "create" and self.character_id is not None:
            raise ValueError("create decisions require a null character_id")
        return self


class CharacterResolutionBatch(StrictExtractionModel):
    decisions: list[CharacterResolutionBatchItem]


class EntityResolutionResult(StrictExtractionModel):
    action: ResolutionAction
    matched_character_id: StrictInt | None
    canonical_name: ShortText
    aliases_to_add: list[ShortText]
    method: ResolutionMethod
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)]
    reason: LongText

    @model_validator(mode="after")
    def matched_id_matches_action(self) -> "EntityResolutionResult":
        if self.action == "merge" and self.matched_character_id is None:
            raise ValueError("merge results require matched_character_id")
        if self.action == "create" and self.matched_character_id is not None:
            raise ValueError("create results require a null matched_character_id")
        return self
