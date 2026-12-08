"""Pydantic request and response schemas."""

from app.schemas.book_parser import ParsedBook, ParsedChapter
from app.schemas.books import (
    BookDetail,
    BookListResponse,
    BookStatusResponse,
    BookSummary,
    BookUploadResponse,
)
from app.schemas.chapters import (
    ChapterDetail,
    ChapterListResponse,
    ChapterReference,
    ChapterSummary,
)
from app.schemas.characters import (
    CharacterDetail,
    CharacterListResponse,
    CharacterReference,
    CharacterSummary,
)
from app.schemas.entity_resolution import (
    CharacterIdentity,
    CharacterResolutionDecision,
    EntityResolutionResult,
)
from app.schemas.events import CharacterTimelineResponse, EventDetail, EventListResponse
from app.schemas.extraction import (
    ChapterExtraction,
    ExtractedCharacter,
    ExtractedEvent,
    ExtractedRelationship,
)
from app.schemas.relationships import (
    RelationshipEdge,
    RelationshipGraphResponse,
    RelationshipNode,
)

__all__ = [
    "ChapterExtraction",
    "BookStatusResponse",
    "BookUploadResponse",
    "BookSummary",
    "BookListResponse",
    "BookDetail",
    "ChapterReference",
    "ChapterSummary",
    "ChapterListResponse",
    "ChapterDetail",
    "CharacterReference",
    "CharacterSummary",
    "CharacterListResponse",
    "CharacterDetail",
    "EventDetail",
    "EventListResponse",
    "CharacterTimelineResponse",
    "RelationshipNode",
    "RelationshipEdge",
    "RelationshipGraphResponse",
    "CharacterIdentity",
    "CharacterResolutionDecision",
    "EntityResolutionResult",
    "ExtractedCharacter",
    "ExtractedEvent",
    "ExtractedRelationship",
    "ParsedBook",
    "ParsedChapter",
]
