"""Insights models — per-student, per-question cognitive-load telemetry."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from framework.extensions import db
from framework.infra.uuid7 import uuid7


def _uuid() -> str:
    return uuid7()


class QuestionInteraction(db.Model):
    __tablename__ = "question_interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    attempt_name: Mapped[str] = mapped_column(String(140), nullable=False)
    question_id: Mapped[str] = mapped_column(
        String(140), ForeignKey("questions.name", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    school_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schools.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dwell_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_answer_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answer_changes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    answer_sequence: Mapped[str | None] = mapped_column(String(64), nullable=True)
    max_scroll_pct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blocks_seen: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blocks_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position_in_attempt: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blocks_seen_idx: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        index=True,
    )

    __table_args__ = (
        UniqueConstraint("kind", "attempt_name", "question_id", name="uq_question_interaction"),
        Index("ix_question_interactions_kind_attempt", "kind", "attempt_name"),
        Index("ix_question_interactions_school_question", "school_id", "question_id"),
    )


__all__ = ["QuestionInteraction"]
