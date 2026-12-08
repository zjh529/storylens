"""Add content hashes and LLM usage counters.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOVEL_USAGE_COLUMNS = (
    "llm_input_tokens",
    "llm_output_tokens",
    "llm_total_tokens",
    "llm_call_count",
    "llm_synthesis_input_tokens",
    "llm_synthesis_output_tokens",
    "llm_synthesis_total_tokens",
    "llm_synthesis_call_count",
    "llm_overhead_input_tokens",
    "llm_overhead_output_tokens",
    "llm_overhead_total_tokens",
    "llm_overhead_call_count",
)
_CHAPTER_USAGE_COLUMNS = (
    "llm_input_tokens",
    "llm_output_tokens",
    "llm_total_tokens",
    "llm_call_count",
)


def upgrade() -> None:
    op.add_column("novels", sa.Column("content_hash", sa.String(length=64), nullable=True))
    op.create_index("ix_novels_content_hash", "novels", ["content_hash"])
    for column in _NOVEL_USAGE_COLUMNS:
        op.add_column(
            "novels",
            sa.Column(column, sa.Integer(), server_default="0", nullable=False),
        )
        op.create_check_constraint(f"novel_{column}_nonnegative", "novels", f"{column} >= 0")
    for column in _CHAPTER_USAGE_COLUMNS:
        op.add_column(
            "chapters",
            sa.Column(column, sa.Integer(), server_default="0", nullable=False),
        )
        op.create_check_constraint(f"chapter_{column}_nonnegative", "chapters", f"{column} >= 0")


def downgrade() -> None:
    for column in reversed(_CHAPTER_USAGE_COLUMNS):
        op.drop_constraint(f"chapter_{column}_nonnegative", "chapters", type_="check")
        op.drop_column("chapters", column)
    for column in reversed(_NOVEL_USAGE_COLUMNS):
        op.drop_constraint(f"novel_{column}_nonnegative", "novels", type_="check")
        op.drop_column("novels", column)
    op.drop_index("ix_novels_content_hash", table_name="novels")
    op.drop_column("novels", "content_hash")
