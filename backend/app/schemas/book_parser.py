from typing import Literal

from pydantic import BaseModel, Field

ChapterDetectionMethod = Literal["heading", "epub_spine", "fallback"]
BookSourceFormat = Literal["txt", "epub"]


class ParsedChapter(BaseModel):
    chapter_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=500)
    raw_text: str = Field(min_length=1)


class ParsedBook(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=300)
    chapters: list[ParsedChapter] = Field(min_length=1)
    source_format: BookSourceFormat
    source_encoding: str
    chapter_detection: ChapterDetectionMethod
    warnings: list[str] = Field(default_factory=list)
