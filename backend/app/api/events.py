from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.api.dependencies import require_book
from app.api.presenters import event_detail
from app.db.session import get_session
from app.models import Chapter, Character, Event, event_characters
from app.schemas.events import EventDetail, EventListResponse

router = APIRouter(tags=["events"])


@router.get("/books/{book_id}/events", response_model=EventListResponse)
async def list_events(
    book_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    character_id: Annotated[int | None, Query(gt=0)] = None,
    importance: Annotated[int | None, Query(ge=1, le=5)] = None,
    chapter_id: Annotated[int | None, Query(gt=0)] = None,
) -> EventListResponse:
    await require_book(session, book_id)
    if character_id is not None:
        character_exists = await session.scalar(
            select(Character.id).where(
                Character.id == character_id,
                Character.novel_id == book_id,
            )
        )
        if character_exists is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Character not found in book",
            )
    if chapter_id is not None:
        chapter_exists = await session.scalar(
            select(Chapter.id).where(
                Chapter.id == chapter_id,
                Chapter.novel_id == book_id,
            )
        )
        if chapter_exists is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found in book",
            )

    statement = (
        select(Event)
        .join(Chapter, Chapter.id == Event.chapter_id)
        .where(Event.novel_id == book_id)
        .options(joinedload(Event.chapter), selectinload(Event.characters))
        .order_by(Chapter.chapter_number, Event.id)
    )
    if character_id is not None:
        statement = statement.join(
            event_characters,
            event_characters.c.event_id == Event.id,
        ).where(event_characters.c.character_id == character_id)
    if importance is not None:
        statement = statement.where(Event.importance == importance)
    if chapter_id is not None:
        statement = statement.where(Event.chapter_id == chapter_id)

    events = list((await session.scalars(statement)).unique().all())
    return EventListResponse(
        items=[event_detail(event) for event in events],
        total=len(events),
    )


@router.get("/events/{event_id}", response_model=EventDetail)
async def get_event(
    event_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> EventDetail:
    event = await session.scalar(
        select(Event)
        .where(Event.id == event_id)
        .options(joinedload(Event.chapter), selectinload(Event.characters))
    )
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return event_detail(event)
