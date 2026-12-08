from pydantic import BaseModel

from app.models.enums import NarrativeScope, RelationshipType
from app.schemas.chapters import ChapterReference


class RelationshipNode(BaseModel):
    id: int
    label: str
    description: str | None
    aliases: list[str]
    first_appearance_chapter_id: int | None
    narrative_scope: NarrativeScope
    narrative_work: str | None


class RelationshipEdge(BaseModel):
    id: int
    source: int
    target: int
    relationship_type: RelationshipType
    description: str
    chapter: ChapterReference
    evidence: str | None
    source_start: int | None = None
    source_end: int | None = None
    narrative_scope: NarrativeScope
    narrative_work: str | None


class RelationshipGraphResponse(BaseModel):
    nodes: list[RelationshipNode]
    edges: list[RelationshipEdge]
