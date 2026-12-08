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
