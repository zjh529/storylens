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
from app.pipeline.job_gate import get_job_gate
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
from app.schemas.usage import LLMUsage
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
    force: Annotated[str | None, Form()] = None,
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
    byte_count = 0
    acquired = False
    try:
        await session.flush()
        destination = stored_book_path(settings.upload_dir, novel.id, source_filename)
        stored = await save_upload(file, destination, max_bytes=settings.max_upload_bytes)
        byte_count = stored.byte_count
        novel.content_hash = stored.content_hash
        if not _form_flag(force):
            existing = await session.scalar(
                select(Novel)
                .where(Novel.content_hash == stored.content_hash, Novel.id != novel.id)
                .order_by(Novel.created_at.desc(), Novel.id.desc())
                .limit(1)
            )
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "duplicate_book",
                        "message": "An identical book already exists",
                        "existing_novel_id": existing.id,
                        "existing_title": existing.title,
                        "existing_status": NovelStatus(existing.status).value,
                    },
                )
        await _acquire_book_job(novel.id)
        acquired = True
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
        if acquired:
            await get_job_gate().release(novel.id)
        if destination is not None:
            delete_stored_book(destination)
        raise
    finally:
        await file.close()

    if destination is None:
        raise RuntimeError("uploaded book was not stored")
    _enqueue_book_job(background_tasks, novel.id, destination)
    logger.info("book uploaded novel_id=%d bytes=%d", novel.id, byte_count)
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
        llm_usage=_llm_usage(novel),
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
    await _acquire_book_job(novel.id)
    try:
        await reset_novel_extraction(session, novel)
        await session.commit()
    except PipelinePersistenceError as exc:
        await session.rollback()
        await get_job_gate().release(novel.id)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except Exception:
        await session.rollback()
        await get_job_gate().release(novel.id)
        raise
    _enqueue_book_job(background_tasks, novel.id, source_path)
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
        llm_usage=_llm_usage(novel),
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

    await _acquire_book_job(novel.id)
    novel.status = NovelStatus.PROCESSING
    novel.error_message = None
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        await get_job_gate().release(novel.id)
        raise
    _enqueue_book_job(background_tasks, novel.id, source_path)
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


def _form_flag(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


async def _acquire_book_job(novel_id: int) -> None:
    if not await get_job_gate().try_acquire(novel_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This book is already being processed",
        )


def _enqueue_book_job(background_tasks: BackgroundTasks, novel_id: int, source_path: Path) -> None:
    background_tasks.add_task(_run_book_job, novel_id, source_path)


async def _run_book_job(novel_id: int, source_path: Path) -> None:
    async def worker() -> None:
        await process_book(novel_id, source_path)

    await get_job_gate().run_acquired(novel_id, worker)


def _llm_usage(novel: Novel) -> LLMUsage:
    return LLMUsage(
        input_tokens=novel.llm_input_tokens,
        output_tokens=novel.llm_output_tokens,
        total_tokens=novel.llm_total_tokens,
        call_count=novel.llm_call_count,
    )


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
