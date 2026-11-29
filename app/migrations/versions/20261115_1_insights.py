"""question_interactions — cognitive-load telemetry per student x question x attempt.

Revision ID: 20261115_1
Revises: 20261114_9
Create Date: 2026-11-15 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261115_1"
down_revision: str | None = "20261114_9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "question_interactions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("attempt_name", sa.String(length=140), nullable=False),
        sa.Column(
            "question_id",
            sa.String(length=140),
            sa.ForeignKey("questions.name", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "school_id",
            sa.String(length=36),
            sa.ForeignKey("schools.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("dwell_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_answer_ms", sa.Integer(), nullable=True),
        sa.Column("answer_changes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("answer_sequence", sa.String(length=64), nullable=True),
        sa.Column("max_scroll_pct", sa.Integer(), nullable=True),
        sa.Column("blocks_seen", sa.Integer(), nullable=True),
        sa.Column("blocks_total", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "kind", "attempt_name", "question_id", name="uq_question_interaction"
        ),
    )
    op.create_index(
        "ix_question_interactions_question_id", "question_interactions", ["question_id"]
    )
    op.create_index("ix_question_interactions_user_id", "question_interactions", ["user_id"])
    op.create_index("ix_question_interactions_school_id", "question_interactions", ["school_id"])
    op.create_index("ix_question_interactions_updated_at", "question_interactions", ["updated_at"])
    op.create_index(
        "ix_question_interactions_kind_attempt",
        "question_interactions",
        ["kind", "attempt_name"],
    )
    op.create_index(
        "ix_question_interactions_school_question",
        "question_interactions",
        ["school_id", "question_id"],
    )


def downgrade() -> None:
    op.drop_table("question_interactions")
