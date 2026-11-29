"""question_interactions — add position_in_attempt and blocks_seen_idx.

Revision ID: 20261116_2
Revises: 20261115_1
Create Date: 2026-11-16 00:00:00.000000

Adds two nullable columns used for Phase 4b analytics:
- ``position_in_attempt``: 0-based index of the question inside its attempt
  (fatigue / sequence effects).
- ``blocks_seen_idx``: comma-separated 0-based indices of rich-text blocks that
  entered the viewport (per-block heatmap).

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261116_2"
down_revision: str | None = "20261115_1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "question_interactions",
        sa.Column("position_in_attempt", sa.Integer(), nullable=True),
    )
    op.add_column(
        "question_interactions",
        sa.Column("blocks_seen_idx", sa.String(length=128), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("question_interactions", "blocks_seen_idx")
    op.drop_column("question_interactions", "position_in_attempt")
