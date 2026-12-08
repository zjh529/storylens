from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import NovelStatus

if TYPE_CHECKING:
    from app.models.chapter import Chapter
    from app.models.character import Character
    from app.models.event import Event
    from app.models.relationship import CharacterRelationship


class Novel(Base):
    __tablename__ = "novels"
    __table_args__ = (
        CheckConstraint("total_chapters >= 0", name="total_chapters_nonnegative"),
        CheckConstraint("processed_chapters >= 0", name="processed_chapters_nonnegative"),
        CheckConstraint(
            "processed_chapters <= total_chapters",
            name="processed_not_above_total",
        ),
        Index("ix_novels_status_created_at", "status", "created_at"),
        Index("ix_novels_content_hash", "content_hash"),
        CheckConstraint("llm_input_tokens >= 0", name="novel_llm_input_tokens_nonnegative"),
        CheckConstraint("llm_output_tokens >= 0", name="novel_llm_output_tokens_nonnegative"),
        CheckConstraint("llm_total_tokens >= 0", name="novel_llm_total_tokens_nonnegative"),
        CheckConstraint("llm_call_count >= 0", name="novel_llm_call_count_nonnegative"),
        CheckConstraint(
            "llm_synthesis_input_tokens >= 0",
            name="novel_llm_synthesis_input_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_synthesis_output_tokens >= 0",
            name="novel_llm_synthesis_output_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_synthesis_total_tokens >= 0",
            name="novel_llm_synthesis_total_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_synthesis_call_count >= 0",
            name="novel_llm_synthesis_call_count_nonnegative",
        ),
        CheckConstraint(
            "llm_overhead_input_tokens >= 0",
            name="novel_llm_overhead_input_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_overhead_output_tokens >= 0",
            name="novel_llm_overhead_output_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_overhead_total_tokens >= 0",
            name="novel_llm_overhead_total_tokens_nonnegative",
        ),
        CheckConstraint(
            "llm_overhead_call_count >= 0",
            name="novel_llm_overhead_call_count_nonnegative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    author: Mapped[str | None] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    generated_summary: Mapped[str | None] = mapped_column(Text)
    narrative_structure: Mapped[dict[str, object]] = mapped_column(
        JSON, default=dict, server_default="{}"
    )
    source_filename: Mapped[str] = mapped_column(String(500))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    llm_input_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_output_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_total_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_call_count: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_synthesis_input_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_synthesis_output_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_synthesis_total_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_synthesis_call_count: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_overhead_input_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_overhead_output_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_overhead_total_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    llm_overhead_call_count: Mapped[int] = mapped_column(default=0, server_default="0")
    status: Mapped[NovelStatus] = mapped_column(
        SQLEnum(
            NovelStatus,
            name="novel_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=NovelStatus.PROCESSING,
        server_default=NovelStatus.PROCESSING.value,
    )
    total_chapters: Mapped[int] = mapped_column(default=0, server_default="0")
    processed_chapters: Mapped[int] = mapped_column(default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)
    chapter_detection: Mapped[str | None] = mapped_column(String(32))
    processing_warnings: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="novel", cascade="all, delete-orphan", passive_deletes=True
    )
    characters: Mapped[list["Character"]] = relationship(
        back_populates="novel", cascade="all, delete-orphan", passive_deletes=True
    )
    events: Mapped[list["Event"]] = relationship(
        back_populates="novel", cascade="all, delete-orphan", passive_deletes=True
    )
    relationships: Mapped[list["CharacterRelationship"]] = relationship(
        back_populates="novel", cascade="all, delete-orphan", passive_deletes=True
    )
