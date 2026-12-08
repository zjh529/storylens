from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Novel


async def require_book(session: AsyncSession, book_id: int) -> Novel:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    return novel
