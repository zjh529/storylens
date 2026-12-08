"""Add parser detection metadata to novels.

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("novels", sa.Column("chapter_detection", sa.String(length=32)))
    op.add_column(
        "novels",
        sa.Column(
            "processing_warnings",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("novels", "processing_warnings")
    op.drop_column("novels", "chapter_detection")
