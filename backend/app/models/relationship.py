from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import NarrativeScope, RelationshipType

if TYPE_CHECKING:
    from app.models.chapter import Chapter
    from app.models.character import Character
    from app.models.novel import Novel


class CharacterRelationship(Base):
    __tablename__ = "relationships"
    __table_args__ = (
        CheckConstraint("source_character_id <> target_character_id", name="different_characters"),
        Index("ix_relationships_novel_type", "novel_id", "relationship_type"),
        Index("ix_relationships_source", "source_character_id"),
        Index("ix_relationships_target", "target_character_id"),
        Index("ix_relationships_chapter_id", "chapter_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    novel_id: Mapped[int] = mapped_column(ForeignKey("novels.id", ondelete="CASCADE"))
    source_character_id: Mapped[int] = mapped_column(
        ForeignKey("characters.id", ondelete="CASCADE")
    )
    target_character_id: Mapped[int] = mapped_column(
        ForeignKey("characters.id", ondelete="CASCADE")
    )
    relationship_type: Mapped[RelationshipType] = mapped_column(
        SQLEnum(
            RelationshipType,
            name="relationship_type",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        )
    )
    description: Mapped[str] = mapped_column(Text)
    narrative_scope: Mapped[NarrativeScope] = mapped_column(
        SQLEnum(
            NarrativeScope,
            name="narrative_scope_relationship",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=NarrativeScope.FRAME,
        server_default=NarrativeScope.FRAME.value,
    )
    narrative_work: Mapped[str] = mapped_column(String(300), default="", server_default="")
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"))
    evidence: Mapped[str | None] = mapped_column(Text)

    novel: Mapped["Novel"] = relationship(back_populates="relationships")
    chapter: Mapped["Chapter"] = relationship(back_populates="relationships")
    source_character: Mapped["Character"] = relationship(
        back_populates="outgoing_relationships", foreign_keys=[source_character_id]
    )
    target_character: Mapped["Character"] = relationship(
        back_populates="incoming_relationships", foreign_keys=[target_character_id]
    )
