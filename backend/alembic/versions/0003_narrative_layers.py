"""Add narrative layers and generated book synthesis.

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-27
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("novels", sa.Column("generated_summary", sa.Text()))
    op.add_column(
        "novels",
        sa.Column("narrative_structure", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
    )
    op.add_column(
        "chapters",
        sa.Column("narrative_segments", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )
    for table in ("characters", "events", "relationships"):
        op.add_column(
            table,
            sa.Column("narrative_scope", sa.String(length=32), server_default="frame", nullable=False),
        )
        op.add_column(
            table,
            sa.Column("narrative_work", sa.String(length=300), server_default="", nullable=False),
        )
    op.drop_constraint("novel_canonical_name", "characters", type_="unique")
    op.create_unique_constraint(
        "novel_scope_work_canonical_name",
        "characters",
        ["novel_id", "narrative_scope", "narrative_work", "canonical_name"],
    )


def downgrade() -> None:
    op.drop_constraint("novel_scope_work_canonical_name", "characters", type_="unique")
    op.create_unique_constraint(
        "novel_canonical_name", "characters", ["novel_id", "canonical_name"]
    )
    for table in ("relationships", "events", "characters"):
        op.drop_column(table, "narrative_work")
        op.drop_column(table, "narrative_scope")
    op.drop_column("chapters", "narrative_segments")
    op.drop_column("novels", "narrative_structure")
    op.drop_column("novels", "generated_summary")
