"""Create StoryLens V1 core tables.

Revision ID: 0001
Revises:
Create Date: 2026-08-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "novels",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("author", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_filename", sa.String(length=500), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "processing",
                "ready",
                "failed",
                name="novel_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="processing",
            nullable=False,
        ),
        sa.Column("total_chapters", sa.Integer(), server_default="0", nullable=False),
        sa.Column("processed_chapters", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "processed_chapters <= total_chapters", name="processed_not_above_total"
        ),
        sa.CheckConstraint("processed_chapters >= 0", name="processed_chapters_nonnegative"),
        sa.CheckConstraint("total_chapters >= 0", name="total_chapters_nonnegative"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_novels_status_created_at", "novels", ["status", "created_at"])

    op.create_table(
        "chapters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("novel_id", sa.Integer(), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["novel_id"], ["novels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("novel_id", "chapter_number", name="novel_chapter_number"),
    )
    op.create_index("ix_chapters_novel_id", "chapters", ["novel_id"])
    op.create_index("ix_chapters_novel_order", "chapters", ["novel_id", "chapter_number"])

    op.create_table(
        "characters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("novel_id", sa.Integer(), nullable=False),
        sa.Column("canonical_name", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("first_appearance_chapter_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["first_appearance_chapter_id"], ["chapters.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["novel_id"], ["novels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("novel_id", "canonical_name", name="novel_canonical_name"),
    )
    op.create_index("ix_characters_novel_id", "characters", ["novel_id"])
    op.create_index(
        "ix_characters_first_appearance_chapter_id",
        "characters",
        ["first_appearance_chapter_id"],
    )
    op.create_index("ix_characters_novel_name", "characters", ["novel_id", "canonical_name"])

    op.create_table(
        "character_aliases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column("alias", sa.String(length=300), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("character_id", "alias", name="character_alias"),
    )
    op.create_index("ix_character_aliases_character_id", "character_aliases", ["character_id"])

    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("novel_id", sa.Integer(), nullable=False),
        sa.Column("chapter_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("importance", sa.Integer(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("source_start", sa.Integer(), nullable=True),
        sa.Column("source_end", sa.Integer(), nullable=True),
        sa.CheckConstraint("importance BETWEEN 1 AND 5", name="importance_range"),
        sa.CheckConstraint("source_end IS NULL OR source_end >= 0", name="source_end_nonnegative"),
        sa.CheckConstraint(
            "source_start IS NULL OR source_start >= 0", name="source_start_nonnegative"
        ),
        sa.CheckConstraint(
            "source_start IS NULL OR source_end IS NULL OR source_end >= source_start",
            name="source_span_order",
        ),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["novel_id"], ["novels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_chapter_id", "events", ["chapter_id"])
    op.create_index("ix_events_novel_importance", "events", ["novel_id", "importance"])

    op.create_table(
        "event_characters",
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("event_id", "character_id"),
    )

    op.create_table(
        "relationships",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("novel_id", sa.Integer(), nullable=False),
        sa.Column("source_character_id", sa.Integer(), nullable=False),
        sa.Column("target_character_id", sa.Integer(), nullable=False),
        sa.Column(
            "relationship_type",
            sa.Enum(
                "family",
                "romantic",
                "friend",
                "enemy",
                "colleague",
                "other",
                name="relationship_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("chapter_id", sa.Integer(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "source_character_id <> target_character_id", name="different_characters"
        ),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["novel_id"], ["novels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_relationships_chapter_id", "relationships", ["chapter_id"])
    op.create_index(
        "ix_relationships_novel_type", "relationships", ["novel_id", "relationship_type"]
    )
    op.create_index("ix_relationships_source", "relationships", ["source_character_id"])
    op.create_index("ix_relationships_target", "relationships", ["target_character_id"])


def downgrade() -> None:
    op.drop_table("relationships")
    op.drop_table("event_characters")
    op.drop_table("events")
    op.drop_table("character_aliases")
    op.drop_table("characters")
    op.drop_table("chapters")
    op.drop_table("novels")
