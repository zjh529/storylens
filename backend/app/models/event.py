from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, Integer, String, Table, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import NarrativeScope

if TYPE_CHECKING:
    from app.models.chapter import Chapter
    from app.models.character import Character
    from app.models.novel import Novel

event_characters = Table(
    "event_characters",
    Base.metadata,
    Column("event_id", ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
    Column("character_id", ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True),
)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("importance BETWEEN 1 AND 5", name="importance_range"),
        CheckConstraint(
            "source_start IS NULL OR source_start >= 0", name="source_start_nonnegative"
        ),
        CheckConstraint("source_end IS NULL OR source_end >= 0", name="source_end_nonnegative"),
        CheckConstraint(
            "source_start IS NULL OR source_end IS NULL OR source_end >= source_start",
            name="source_span_order",
        ),
        Index("ix_events_novel_importance", "novel_id", "importance"),
        Index("ix_events_chapter_id", "chapter_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    novel_id: Mapped[int] = mapped_column(ForeignKey("novels.id", ondelete="CASCADE"))
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    narrative_scope: Mapped[NarrativeScope] = mapped_column(
        SQLEnum(
            NarrativeScope,
            name="narrative_scope_event",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=NarrativeScope.FRAME,
        server_default=NarrativeScope.FRAME.value,
    )
    narrative_work: Mapped[str] = mapped_column(String(300), default="", server_default="")
    importance: Mapped[int] = mapped_column(Integer)
    evidence: Mapped[str] = mapped_column(Text)
    source_start: Mapped[int | None] = mapped_column(Integer)
    source_end: Mapped[int | None] = mapped_column(Integer)

    novel: Mapped["Novel"] = relationship(back_populates="events")
    chapter: Mapped["Chapter"] = relationship(back_populates="events")
    characters: Mapped[list["Character"]] = relationship(
        secondary=event_characters, back_populates="events"
    )
