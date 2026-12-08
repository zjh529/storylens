from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import NarrativeScope

if TYPE_CHECKING:
    from app.models.chapter import Chapter
    from app.models.event import Event
    from app.models.novel import Novel
    from app.models.relationship import CharacterRelationship


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        UniqueConstraint(
            "novel_id",
            "narrative_scope",
            "narrative_work",
            "canonical_name",
            name="novel_scope_work_canonical_name",
        ),
        Index("ix_characters_novel_name", "novel_id", "canonical_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    novel_id: Mapped[int] = mapped_column(ForeignKey("novels.id", ondelete="CASCADE"), index=True)
    canonical_name: Mapped[str] = mapped_column(String(300))
    narrative_scope: Mapped[NarrativeScope] = mapped_column(
        SQLEnum(
            NarrativeScope,
            name="narrative_scope",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=NarrativeScope.FRAME,
        server_default=NarrativeScope.FRAME.value,
    )
    narrative_work: Mapped[str] = mapped_column(String(300), default="", server_default="")
    description: Mapped[str | None] = mapped_column(Text)
    first_appearance_chapter_id: Mapped[int | None] = mapped_column(
        ForeignKey("chapters.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    novel: Mapped["Novel"] = relationship(back_populates="characters")
    first_appearance: Mapped["Chapter | None"] = relationship(
        foreign_keys=[first_appearance_chapter_id]
    )
    aliases: Mapped[list["CharacterAlias"]] = relationship(
        back_populates="character", cascade="all, delete-orphan", passive_deletes=True
    )
    events: Mapped[list["Event"]] = relationship(
        secondary="event_characters", back_populates="characters"
    )
    outgoing_relationships: Mapped[list["CharacterRelationship"]] = relationship(
        back_populates="source_character",
        foreign_keys="CharacterRelationship.source_character_id",
        passive_deletes=True,
    )
    incoming_relationships: Mapped[list["CharacterRelationship"]] = relationship(
        back_populates="target_character",
        foreign_keys="CharacterRelationship.target_character_id",
        passive_deletes=True,
    )


class CharacterAlias(Base):
    __tablename__ = "character_aliases"
    __table_args__ = (UniqueConstraint("character_id", "alias", name="character_alias"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(
        ForeignKey("characters.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(300))

    character: Mapped["Character"] = relationship(back_populates="aliases")
