from pydantic import BaseModel

from app.schemas.usage import LLMUsage


class ChapterReference(BaseModel):
    id: int
    chapter_number: int
    title: str


class ChapterSummary(ChapterReference):
    novel_id: int
    summary: str | None
    event_count: int
    narrative_segments: list[dict[str, object]]
    llm_usage: LLMUsage


class ChapterListResponse(BaseModel):
    items: list[ChapterSummary]
    total: int


class ChapterDetail(ChapterSummary):
    raw_text: str
