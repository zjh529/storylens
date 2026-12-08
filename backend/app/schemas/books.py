from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.enums import NovelStatus
from app.schemas.book_parser import ChapterDetectionMethod
from app.schemas.usage import LLMUsage


class BookUploadResponse(BaseModel):
    novel_id: int
    status: Literal[NovelStatus.PROCESSING]


class BookStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    novel_id: int
    status: NovelStatus
    total_chapters: int
    processed_chapters: int
    error_message: str | None
    chapter_detection: ChapterDetectionMethod | None
    processing_warnings: list[str]
    llm_usage: LLMUsage


class BookSummary(BaseModel):
    id: int
    title: str
    author: str | None
    description: str | None
    status: NovelStatus
    total_chapters: int
    processed_chapters: int
    created_at: datetime
    updated_at: datetime


class BookListResponse(BaseModel):
    items: list[BookSummary]
    total: int


class BookDetail(BookSummary):
    source_filename: str
    error_message: str | None
    chapter_detection: ChapterDetectionMethod | None
    processing_warnings: list[str]
    generated_summary: str | None
    narrative_structure: dict[str, object]
    llm_usage: LLMUsage
