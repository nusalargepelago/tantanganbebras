"""Insights presenters — wire serialization for analytics rows."""
from __future__ import annotations

from framework.base import PresenterBase


class QuestionInsightOut(PresenterBase):
    name: str
    question_code: str = PresenterBase.field(alias="questionCode")
    category: str
    difficulty_level: str = PresenterBase.field(alias="difficultyLevel")
    attempts: int
    avg_dwell_ms: int | None = PresenterBase.field(None, alias="avgDwellMs")
    avg_dwell_correct_ms: int | None = PresenterBase.field(None, alias="avgDwellCorrectMs")
    avg_dwell_wrong_ms: int | None = PresenterBase.field(None, alias="avgDwellWrongMs")
    avg_first_answer_ms: int | None = PresenterBase.field(None, alias="avgFirstAnswerMs")
    avg_deliberation_ms: int | None = PresenterBase.field(None, alias="avgDeliberationMs")
    dwell_p50_ms: int | None = PresenterBase.field(None, alias="dwellP50Ms")
    dwell_p90_ms: int | None = PresenterBase.field(None, alias="dwellP90Ms")
    accuracy_pct: float | None = PresenterBase.field(None, alias="accuracyPct")
    rapid_guess_pct: float | None = PresenterBase.field(None, alias="rapidGuessPct")
    flip_flop_pct: float | None = PresenterBase.field(None, alias="flipFlopPct")
    drop_off_pct: float | None = PresenterBase.field(None, alias="dropOffPct")
    avg_scroll_pct: int | None = PresenterBase.field(None, alias="avgScrollPct")
    block_readership: float | None = PresenterBase.field(None, alias="blockReadership")
    word_count: int | None = PresenterBase.field(None, alias="wordCount")
    avg_dwell_per_100_words: int | None = PresenterBase.field(
        None, alias="avgDwellPer100Words"
    )
    overload: bool = False
    flags: list[str] = []

    @classmethod
    def from_row(cls, row: dict) -> QuestionInsightOut:
        return cls(**row)


class QuestionInsightDetailOut(QuestionInsightOut):
    distractor: dict[str, int] = {}
    dwell_buckets: dict[str, int] = PresenterBase.field({}, alias="dwellBuckets")
    scroll_depth_buckets: dict[str, int] = PresenterBase.field(
        {}, alias="scrollDepthBuckets"
    )
    readership_buckets: dict[str, int] = PresenterBase.field({}, alias="readershipBuckets")
    avg_blocks_seen: int | None = PresenterBase.field(None, alias="avgBlocksSeen")
    avg_blocks_total: int | None = PresenterBase.field(None, alias="avgBlocksTotal")
    block_heatmap: dict[str, int] = PresenterBase.field({}, alias="blockHeatmap")
    block_count: int | None = PresenterBase.field(None, alias="blockCount")
    option_dwell: dict[str, int] = PresenterBase.field({}, alias="optionDwell")


class EventInsightOut(PresenterBase):
    name: str
    event_name: str = PresenterBase.field(alias="eventName")
    category: str
    time_limit: int = PresenterBase.field(alias="timeLimit")
    event_deadline: str | None = PresenterBase.field(None, alias="eventDeadline")
    attempts: int
    completion_pct: float | None = PresenterBase.field(None, alias="completionPct")
    avg_score: float | None = PresenterBase.field(None, alias="avgScore")
    accuracy_pct: float | None = PresenterBase.field(None, alias="accuracyPct")
    avg_dwell_ms: int | None = PresenterBase.field(None, alias="avgDwellMs")
    rapid_guess_pct: float | None = PresenterBase.field(None, alias="rapidGuessPct")
    overload: bool = False
    flags: list[str] = []

    @classmethod
    def from_row(cls, row: dict) -> EventInsightOut:
        return cls(**row)


class EventInsightDetailOut(EventInsightOut):
    questions: list[dict] = []
    drop_off_by_position: dict[str, int] = PresenterBase.field(
        {}, alias="dropOffByPosition"
    )


class StudentInsightOut(PresenterBase):
    user_id: str = PresenterBase.field(alias="userId")
    name: str
    email: str
    school_id: str = PresenterBase.field(alias="schoolId")
    school_name: str | None = PresenterBase.field(None, alias="schoolName")
    category: str
    status: str
    attempts: int
    accuracy_pct: float | None = PresenterBase.field(None, alias="accuracyPct")
    avg_dwell_ms: int | None = PresenterBase.field(None, alias="avgDwellMs")
    overload: bool = False
    flags: list[str] = []

    @classmethod
    def from_row(cls, row: dict) -> StudentInsightOut:
        return cls(**row)


class StudentInsightDetailOut(StudentInsightOut):
    questions: list[dict] = []
    struggling_count: int = PresenterBase.field(0, alias="strugglingCount")
    first_half_accuracy_pct: float | None = PresenterBase.field(
        None, alias="firstHalfAccuracyPct"
    )
    second_half_accuracy_pct: float | None = PresenterBase.field(
        None, alias="secondHalfAccuracyPct"
    )
    trend: str = "stable"


__all__ = [
    "EventInsightDetailOut",
    "EventInsightOut",
    "QuestionInsightDetailOut",
    "QuestionInsightOut",
    "StudentInsightDetailOut",
    "StudentInsightOut",
]
