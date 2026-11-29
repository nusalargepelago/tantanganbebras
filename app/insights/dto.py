"""DTO — insights ingest payloads."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from framework.base import DTOBase


class InteractionIn(DTOBase):
    question_id: str = DTOBase.field(alias="questionId", min_length=1, max_length=140)
    dwell_ms: int = DTOBase.field(alias="dwellMs", ge=0, le=86_400_000)
    first_answer_ms: int | None = DTOBase.field(None, alias="firstAnswerMs", ge=0, le=86_400_000)
    answer_changes: int = DTOBase.field(0, alias="answerChanges", ge=0, le=10_000)
    answer_sequence: str | None = DTOBase.field(None, alias="answerSequence", max_length=64)
    max_scroll_pct: int | None = DTOBase.field(None, alias="maxScrollPct", ge=0, le=100)
    blocks_seen: int | None = DTOBase.field(None, alias="blocksSeen", ge=0, le=10_000)
    blocks_total: int | None = DTOBase.field(None, alias="blocksTotal", ge=0, le=10_000)
    position_in_attempt: int | None = DTOBase.field(
        None, alias="positionInAttempt", ge=0, le=10_000
    )
    blocks_seen_idx: str | None = DTOBase.field(None, alias="blocksSeenIdx", max_length=128)


class InteractionBatchIn(DTOBase):
    kind: Literal["practice", "event"]
    attempt: str = DTOBase.field(alias="attempt", min_length=1, max_length=140)
    interactions: list[InteractionIn] = Field(min_length=1, max_length=100)


__all__ = ["InteractionBatchIn", "InteractionIn"]
