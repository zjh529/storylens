from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.novel import Novel
    from app.models.relationship import CharacterRelationship


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (
        UniqueConstraint("novel_id", "chapter_number", name="novel_chapter_number"),
        Index("ix_chapters_novel_order", "novel_id", "chapter_number"),
        CheckConstraint("llm_input_tokens >= 0", name="chapter_llm_input_tokens_nonnegative"),
        CheckConstraint("llm_output_tokens >= 0", name="chapter_llm_output_tokens_nonnegative"),
        CheckConstraint("llm_total_tokens >= 0", name="chapter_llm_total_tokens_nonnegative"),
        CheckConstraint("llm_call_count >= 0", name="chapter_llm_call_count_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    novel_id: Mapped[int] = mapped_column(ForeignKey("novels.id", ondelete="CASCADE"), index=True)
    chapter_number: Mapped[int]
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str | None] = mapped_column(Text)
    narrative_segments: Mapped[list[dict[str, object]]] = mapped_column(
        JSON, default=list, server_default="[]"
    )
    raw_text: Mapped[str] = mapped_column(Text)
    llm_input_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_output_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_total_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_call_count: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    novel: Mapped["Novel"] = relationship(back_populates="chapters")
    events: Mapped[list["Event"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan", passive_deletes=True
    )
    relationships: Mapped[list["CharacterRelationship"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan", passive_deletes=True
    )
