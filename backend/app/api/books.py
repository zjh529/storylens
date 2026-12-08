import logging
from pathlib import Path
from typing import Annotated, cast

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_session
from app.models import Novel, NovelStatus
from app.pipeline.persistence import PipelinePersistenceError, reset_novel_extraction
from app.pipeline.process_book import process_book
from app.schemas.book_parser import ChapterDetectionMethod
from app.schemas.books import (
    BookDetail,
    BookListResponse,
    BookStatusResponse,
    BookSummary,
    BookUploadResponse,
)
from app.services.book_storage import (
    BookStorageError,
    BookUploadTooLargeError,
    EmptyBookUploadError,
    delete_stored_book,
    save_upload,
    stored_book_path,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/books", tags=["books"])
SUPPORTED_SUFFIXES = {".txt", ".epub"}


@router.get("", response_model=BookListResponse)
async def list_books(session: Annotated[AsyncSession, Depends(get_session)]) -> BookListResponse:
    novels = list(
        (
            await session.scalars(select(Novel).order_by(Novel.created_at.desc(), Novel.id.desc()))
        ).all()
    )
    return BookListResponse(
        items=[_book_summary(novel) for novel in novels],
        total=len(novels),
    )


@router.post("", response_model=BookUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_book(
    background_tasks: BackgroundTasks,
    file: Annotated[UploadFile, File(description="UTF-8/GB18030 TXT or EPUB novel")],
    session: Annotated[AsyncSession, Depends(get_session)],
    title: Annotated[str | None, Form(max_length=300)] = None,
    author: Annotated[str | None, Form(max_length=300)] = None,
    description: Annotated[str | None, Form(max_length=8_000)] = None,
) -> BookUploadResponse:
    source_filename = Path(file.filename or "").name
    suffix = Path(source_filename).suffix.lower()
    if not source_filename or suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only .txt and .epub files are supported",
        )

    novel = Novel(
        title=_clean_optional(title) or Path(source_filename).stem,
        author=_clean_optional(author),
        description=_clean_optional(description),
        source_filename=source_filename,
        status=NovelStatus.PROCESSING,
        total_chapters=0,
        processed_chapters=0,
        processing_warnings=[],
    )
    session.add(novel)
    destination: Path | None = None
    try:
        await session.flush()
        destination = stored_book_path(settings.upload_dir, novel.id, source_filename)
        byte_count = await save_upload(file, destination, max_bytes=settings.max_upload_bytes)
        await session.commit()
    except BookUploadTooLargeError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)
        ) from exc
    except EmptyBookUploadError as exc:
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except BookStorageError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not store uploaded book",
        ) from exc
    except Exception:
        await session.rollback()
        if destination is not None:
            delete_stored_book(destination)
        raise
    finally:
        await file.close()

    logger.info("book uploaded novel_id=%d bytes=%d", novel.id, byte_count)
    background_tasks.add_task(process_book, novel.id, destination)
    return BookUploadResponse(novel_id=novel.id, status=NovelStatus.PROCESSING)


@router.get("/{book_id}/status", response_model=BookStatusResponse)
async def get_book_status(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> BookStatusResponse:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    return BookStatusResponse(
        novel_id=novel.id,
        status=novel.status,
        total_chapters=novel.total_chapters,
        processed_chapters=novel.processed_chapters,
        error_message=novel.error_message,
        chapter_detection=cast(ChapterDetectionMethod | None, novel.chapter_detection),
        processing_warnings=novel.processing_warnings or [],
    )


@router.post(
    "/{book_id}/reprocess",
    response_model=BookUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_book(
    book_id: int,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BookUploadResponse:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    source_path = stored_book_path(settings.upload_dir, novel.id, novel.source_filename)
    if not source_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The uploaded source file is unavailable",
        )
    try:
        await reset_novel_extraction(session, novel)
        await session.commit()
    except PipelinePersistenceError as exc:
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    background_tasks.add_task(process_book, novel.id, source_path)
    logger.info("book reprocessing scheduled novel_id=%d", novel.id)
    return BookUploadResponse(novel_id=novel.id, status=NovelStatus.PROCESSING)


@router.get("/{book_id}", response_model=BookDetail)
async def get_book(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> BookDetail:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    summary = _book_summary(novel)
    return BookDetail(
        **summary.model_dump(),
        source_filename=novel.source_filename,
        error_message=novel.error_message,
        chapter_detection=cast(ChapterDetectionMethod | None, novel.chapter_detection),
        processing_warnings=novel.processing_warnings or [],
        generated_summary=novel.generated_summary,
        narrative_structure=novel.narrative_structure or {},
    )


@router.post(
    "/{book_id}/retry",
    response_model=BookUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_book(
    book_id: int,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BookUploadResponse:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    if novel.status is not NovelStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a failed book can be retried",
        )

    source_path = stored_book_path(settings.upload_dir, novel.id, novel.source_filename)
    if not source_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The uploaded source file is unavailable",
        )

    novel.status = NovelStatus.PROCESSING
    novel.error_message = None
    await session.commit()
    background_tasks.add_task(process_book, novel.id, source_path)
    logger.info(
        "book retry scheduled novel_id=%d resume_after=%d",
        novel.id,
        novel.processed_chapters,
    )
    return BookUploadResponse(novel_id=novel.id, status=NovelStatus.PROCESSING)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(
    book_id: int, session: Annotated[AsyncSession, Depends(get_session)]
) -> Response:
    novel = await session.get(Novel, book_id)
    if novel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    if novel.status is NovelStatus.PROCESSING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A processing book cannot be deleted",
        )

    source_path = stored_book_path(settings.upload_dir, novel.id, novel.source_filename)
    await session.delete(novel)
    await session.commit()
    try:
        delete_stored_book(source_path)
    except OSError:
        logger.warning("stored book cleanup failed novel_id=%d", book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def _book_summary(novel: Novel) -> BookSummary:
    return BookSummary(
        id=novel.id,
        title=novel.title,
        author=novel.author,
        description=novel.description,
        status=novel.status,
        total_chapters=novel.total_chapters,
        processed_chapters=novel.processed_chapters,
        created_at=novel.created_at,
        updated_at=novel.updated_at,
    )
