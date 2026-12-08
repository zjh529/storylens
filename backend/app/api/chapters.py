from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_book
from app.db.session import get_session
from app.models import Chapter, Event
from app.schemas.chapters import ChapterDetail, ChapterListResponse, ChapterSummary
from app.schemas.usage import LLMUsage

router = APIRouter(tags=["chapters"])


@router.get("/books/{book_id}/chapters", response_model=ChapterListResponse)
async def list_chapters(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> ChapterListResponse:
    await require_book(session, book_id)
    rows = (
        await session.execute(
            select(Chapter, func.count(Event.id))
            .outerjoin(Event, Event.chapter_id == Chapter.id)
            .where(Chapter.novel_id == book_id)
            .group_by(Chapter.id)
            .order_by(Chapter.chapter_number, Chapter.id)
        )
    ).all()
    items = [_chapter_summary(chapter, event_count) for chapter, event_count in rows]
    return ChapterListResponse(items=items, total=len(items))


@router.get("/chapters/{chapter_id}", response_model=ChapterDetail)
async def get_chapter(
    chapter_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> ChapterDetail:
    row = (
        await session.execute(
            select(Chapter, func.count(Event.id))
            .outerjoin(Event, Event.chapter_id == Chapter.id)
            .where(Chapter.id == chapter_id)
            .group_by(Chapter.id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found")
    chapter, event_count = row
    summary = _chapter_summary(chapter, event_count)
    return ChapterDetail(**summary.model_dump(), raw_text=chapter.raw_text)


def _chapter_summary(chapter: Chapter, event_count: int) -> ChapterSummary:
    return ChapterSummary(
        id=chapter.id,
        novel_id=chapter.novel_id,
        chapter_number=chapter.chapter_number,
        title=chapter.title,
        summary=chapter.summary,
        event_count=event_count,
        narrative_segments=chapter.narrative_segments or [],
        llm_usage=LLMUsage(
            input_tokens=chapter.llm_input_tokens,
            output_tokens=chapter.llm_output_tokens,
            total_tokens=chapter.llm_total_tokens,
            call_count=chapter.llm_call_count,
        ),
    )
