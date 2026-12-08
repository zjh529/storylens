from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.api.dependencies import require_book
from app.api.presenters import chapter_reference
from app.db.session import get_session
from app.models import Chapter, Character, CharacterRelationship
from app.schemas.relationships import (
    RelationshipEdge,
    RelationshipGraphResponse,
    RelationshipNode,
)

router = APIRouter(tags=["relationships"])


@router.get("/books/{book_id}/relationships", response_model=RelationshipGraphResponse)
async def get_relationship_graph(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> RelationshipGraphResponse:
    await require_book(session, book_id)
    characters = list(
        (
            await session.scalars(
                select(Character)
                .where(Character.novel_id == book_id)
                .options(selectinload(Character.aliases))
                .order_by(Character.id)
            )
        )
        .unique()
        .all()
    )
    relationships = list(
        (
            await session.scalars(
                select(CharacterRelationship)
                .join(Chapter, Chapter.id == CharacterRelationship.chapter_id)
                .where(CharacterRelationship.novel_id == book_id)
                .options(joinedload(CharacterRelationship.chapter))
                .order_by(Chapter.chapter_number, CharacterRelationship.id)
            )
        )
        .unique()
        .all()
    )
    edges: list[RelationshipEdge] = []
    for relationship in relationships:
        source_start, source_end = _evidence_span(
            relationship.chapter.raw_text, relationship.evidence
        )
        edges.append(
            RelationshipEdge(
                id=relationship.id,
                source=relationship.source_character_id,
                target=relationship.target_character_id,
                relationship_type=relationship.relationship_type,
                description=relationship.description,
                chapter=chapter_reference(relationship.chapter),
                evidence=relationship.evidence,
                source_start=source_start,
                source_end=source_end,
                narrative_scope=relationship.narrative_scope,
                narrative_work=relationship.narrative_work or None,
            )
        )
    return RelationshipGraphResponse(
        nodes=[
            RelationshipNode(
                id=character.id,
                label=character.canonical_name,
                description=character.description,
                aliases=sorted(alias.alias for alias in character.aliases),
                first_appearance_chapter_id=character.first_appearance_chapter_id,
                narrative_scope=character.narrative_scope,
                narrative_work=character.narrative_work or None,
            )
            for character in characters
        ],
        edges=edges,
    )


def _evidence_span(raw_text: str, evidence: str | None) -> tuple[int | None, int | None]:
    if not evidence:
        return None, None
    start = raw_text.find(evidence)
    if start < 0:
        return None, None
    return start, start + len(evidence)
