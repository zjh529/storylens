from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.api.dependencies import require_book
from app.api.presenters import character_summary, event_detail
from app.db.session import get_session
from app.models import Chapter, Character, CharacterRelationship, Event, event_characters
from app.schemas.characters import CharacterDetail, CharacterListResponse
from app.schemas.events import CharacterTimelineResponse

router = APIRouter(tags=["characters"])


@router.get("/books/{book_id}/characters", response_model=CharacterListResponse)
async def list_characters(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> CharacterListResponse:
    await require_book(session, book_id)
    event_counts = (
        select(
            event_characters.c.character_id,
            func.count(event_characters.c.event_id).label("event_count"),
        )
        .group_by(event_characters.c.character_id)
        .subquery()
    )
    rows = (
        (
            await session.execute(
                select(Character, func.coalesce(event_counts.c.event_count, 0))
                .outerjoin(
                    event_counts,
                    event_counts.c.character_id == Character.id,
                )
                .where(Character.novel_id == book_id)
                .options(
                    selectinload(Character.aliases),
                    joinedload(Character.first_appearance),
                )
                .order_by(Character.canonical_name, Character.id)
            )
        )
        .unique()
        .all()
    )
    items = [
        character_summary(character, event_count=event_count) for character, event_count in rows
    ]
    return CharacterListResponse(items=items, total=len(items))


@router.get("/characters/{character_id}", response_model=CharacterDetail)
async def get_character(
    character_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> CharacterDetail:
    character = await _load_character(session, character_id)
    if character is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")
    event_count = await _character_event_count(session, character_id)
    relationship_count = await session.scalar(
        select(func.count())
        .select_from(CharacterRelationship)
        .where(
            or_(
                CharacterRelationship.source_character_id == character_id,
                CharacterRelationship.target_character_id == character_id,
            )
        )
    )
    summary = character_summary(character, event_count=event_count)
    return CharacterDetail(**summary.model_dump(), relationship_count=relationship_count or 0)


@router.get("/characters/{character_id}/timeline", response_model=CharacterTimelineResponse)
async def get_character_timeline(
    character_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> CharacterTimelineResponse:
    character = await _load_character(session, character_id)
    if character is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")
    events = list(
        (
            await session.scalars(
                select(Event)
                .join(event_characters, event_characters.c.event_id == Event.id)
                .join(Chapter, Chapter.id == Event.chapter_id)
                .where(event_characters.c.character_id == character_id)
                .options(joinedload(Event.chapter), selectinload(Event.characters))
                .order_by(Chapter.chapter_number, Event.id)
            )
        )
        .unique()
        .all()
    )
    return CharacterTimelineResponse(
        character=character_summary(character, event_count=len(events)),
        events=[event_detail(event) for event in events],
    )


async def _load_character(session: AsyncSession, character_id: int) -> Character | None:
    return cast(
        Character | None,
        await session.scalar(
            select(Character)
            .where(Character.id == character_id)
            .options(
                selectinload(Character.aliases),
                joinedload(Character.first_appearance),
            )
        ),
    )


async def _character_event_count(session: AsyncSession, character_id: int) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(event_characters)
        .where(event_characters.c.character_id == character_id)
    )
    return count or 0
