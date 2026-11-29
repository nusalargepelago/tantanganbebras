"""Insights repositories — aggregation queries only, no commit boundary."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import and_, case, func

from app.event.models import (
    EventAttempt,
    EventAttemptAnswer,
    EventAttemptQuestion,
    EventQuestion,
)
from app.insights.models import QuestionInteraction
from app.practice.models import Practice, PracticeAnswer
from app.student.models import Student
from framework.base import RepositoryBase
from framework.extensions import db


class InteractionRepository(RepositoryBase[QuestionInteraction]):
    model = QuestionInteraction

    def find_by_key(self, kind: str, attempt_name: str, question_id: str):
        return (
            db.session.query(QuestionInteraction)
            .filter_by(kind=kind, attempt_name=attempt_name, question_id=question_id)
            .one_or_none()
        )

    @staticmethod
    def _scope(query, school_id: str | None):
        """Restrict to a school, or (unscoped) drop school-less staff test rows."""
        if school_id is not None:
            return query.filter(QuestionInteraction.school_id == school_id)
        return query.filter(QuestionInteraction.school_id.isnot(None))

    def global_avg_dwell(self, school_id: str | None = None) -> float | None:
        query = db.session.query(func.avg(QuestionInteraction.dwell_ms))
        return self._scope(query, school_id).scalar()

    def rows_for_questions(self, names: list[str], school_id: str | None = None):
        query = db.session.query(QuestionInteraction).filter(
            QuestionInteraction.question_id.in_(names)
        )
        return self._scope(query, school_id).all()

    def attempt_names(self, names: list[str], school_id: str | None = None) -> dict[str, set[str]]:
        query = db.session.query(
            QuestionInteraction.kind, QuestionInteraction.attempt_name
        ).filter(QuestionInteraction.question_id.in_(names))
        query = self._scope(query, school_id)
        out: dict[str, set[str]] = {"practice": set(), "event": set()}
        for kind, attempt in query.distinct():
            out.setdefault(kind, set()).add(attempt)
        return out

    def unfinished_attempts(self, kind: str, attempt_names: set[str]) -> set[str]:
        if not attempt_names:
            return set()
        if kind == "practice":
            rows = db.session.query(Practice.name).filter(
                Practice.name.in_(attempt_names), Practice.finished_at.is_(None)
            )
        else:
            rows = db.session.query(EventAttempt.name).filter(
                EventAttempt.name.in_(attempt_names), EventAttempt.finished_at.is_(None)
            )
        return {row[0] for row in rows}

    def answer_stats(self, kind: str, names: list[str], attempt_names: set[str]):
        """Return {question_id: [total, correct]} for the given attempt scope."""
        if not attempt_names or not names:
            return {}
        if kind == "practice":
            rows = (
                db.session.query(
                    PracticeAnswer.question_id,
                    func.count(PracticeAnswer.id),
                    func.coalesce(
                        func.sum(
                            case((PracticeAnswer.is_correct.is_(True), 1), else_=0)
                        ),
                        0,
                    ),
                )
                .filter(
                    PracticeAnswer.question_id.in_(names),
                    PracticeAnswer.practice_id.in_(attempt_names),
                )
                .group_by(PracticeAnswer.question_id)
                .all()
            )
            return {qid: [int(t), int(c)] for qid, t, c in rows}
        rows = (
            db.session.query(
                EventAttemptQuestion.question_id,
                func.count(EventAttemptAnswer.id),
                func.coalesce(
                    func.sum(
                        case((EventAttemptAnswer.is_correct.is_(True), 1), else_=0)
                    ),
                    0,
                ),
            )
            .join(
                EventAttemptAnswer,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .filter(
                EventAttemptQuestion.question_id.in_(names),
                EventAttemptQuestion.event_attempt_id.in_(attempt_names),
            )
            .group_by(EventAttemptQuestion.question_id)
            .all()
        )
        return {qid: [int(t), int(c)] for qid, t, c in rows}

    def correctness_by_attempt(
        self, kind: str, names: list[str], attempt_names: set[str]
    ) -> dict[tuple[str, str], bool]:
        """Return {(attempt_name, question_id): is_correct} for dwell splits."""
        if not attempt_names or not names:
            return {}
        out: dict[tuple[str, str], bool] = {}
        if kind == "practice":
            rows = (
                db.session.query(
                    PracticeAnswer.practice_id,
                    PracticeAnswer.question_id,
                    PracticeAnswer.is_correct,
                )
                .filter(
                    PracticeAnswer.question_id.in_(names),
                    PracticeAnswer.practice_id.in_(attempt_names),
                )
                .all()
            )
            for attempt, qid, correct in rows:
                out[(str(attempt), str(qid))] = bool(correct)
            return out
        rows = (
            db.session.query(
                EventAttemptQuestion.event_attempt_id,
                EventAttemptQuestion.question_id,
                EventAttemptAnswer.is_correct,
            )
            .join(
                EventAttemptAnswer,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .filter(
                EventAttemptQuestion.question_id.in_(names),
                EventAttemptQuestion.event_attempt_id.in_(attempt_names),
            )
            .all()
        )
        for attempt, qid, correct in rows:
            out[(str(attempt), str(qid))] = bool(correct)
        return out

    def final_answers(self, kind: str, names: list[str], attempt_names: set[str]):
        """Return [(question_id, answer)] for distractor analysis (A-D only)."""
        if not attempt_names or not names:
            return []
        letters = ["A", "B", "C", "D"]
        if kind == "practice":
            rows = (
                db.session.query(
                    PracticeAnswer.question_id, func.upper(PracticeAnswer.answer)
                )
                .filter(
                    PracticeAnswer.question_id.in_(names),
                    PracticeAnswer.practice_id.in_(attempt_names),
                    func.upper(PracticeAnswer.answer).in_(letters),
                )
                .all()
            )
            return [(qid, str(ans).upper()) for qid, ans in rows]
        rows = (
            db.session.query(
                EventAttemptQuestion.question_id, func.upper(EventAttemptAnswer.answer)
            )
            .join(
                EventAttemptAnswer,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .filter(
                EventAttemptQuestion.question_id.in_(names),
                EventAttemptQuestion.event_attempt_id.in_(attempt_names),
                func.upper(EventAttemptAnswer.answer).in_(letters),
            )
            .all()
        )
        return [(qid, str(ans).upper()) for qid, ans in rows]

    def dwell_by_option(
        self, kind: str, names: list[str], attempt_names: set[str]
    ) -> list[tuple[str, str, int]]:
        """Return [(question_id, answer_letter, dwell_ms)] joined on attempt+question."""
        if not attempt_names or not names:
            return []
        letters = ["A", "B", "C", "D"]
        if kind == "practice":
            rows = (
                db.session.query(
                    QuestionInteraction.question_id,
                    func.upper(PracticeAnswer.answer),
                    QuestionInteraction.dwell_ms,
                )
                .join(
                    PracticeAnswer,
                    and_(
                        PracticeAnswer.practice_id == QuestionInteraction.attempt_name,
                        PracticeAnswer.question_id == QuestionInteraction.question_id,
                    ),
                )
                .filter(
                    QuestionInteraction.question_id.in_(names),
                    QuestionInteraction.attempt_name.in_(attempt_names),
                    func.upper(PracticeAnswer.answer).in_(letters),
                )
                .all()
            )
            return [(str(qid), str(ans).upper(), int(dwell)) for qid, ans, dwell in rows]
        rows = (
            db.session.query(
                QuestionInteraction.question_id,
                func.upper(EventAttemptAnswer.answer),
                QuestionInteraction.dwell_ms,
            )
            .join(
                EventAttemptQuestion,
                and_(
                    EventAttemptQuestion.event_attempt_id == QuestionInteraction.attempt_name,
                    EventAttemptQuestion.question_id == QuestionInteraction.question_id,
                ),
            )
            .join(
                EventAttemptAnswer,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .filter(
                QuestionInteraction.question_id.in_(names),
                QuestionInteraction.attempt_name.in_(attempt_names),
                func.upper(EventAttemptAnswer.answer).in_(letters),
            )
            .all()
        )
        return [(str(qid), str(ans).upper(), int(dwell)) for qid, ans, dwell in rows]

    # --- event-level aggregation -----------------------------------------

    def scoped_event_names(self, school_id: str | None = None) -> set[str]:
        """Event names that have at least one *student* attempt (optionally school-scoped)."""
        query = (
            db.session.query(EventAttempt.event_id)
            .join(Student, Student.user_id == EventAttempt.student_id)
            .filter(Student.school_id.isnot(None))
            .distinct()
        )
        if school_id is not None:
            query = query.filter(Student.school_id == school_id)
        return {row[0] for row in query}

    def event_attempts(self, event_name: str, school_id: str | None = None):
        query = (
            db.session.query(EventAttempt)
            .join(Student, Student.user_id == EventAttempt.student_id)
            .filter(EventAttempt.event_id == event_name, Student.school_id.isnot(None))
        )
        if school_id is not None:
            query = query.filter(Student.school_id == school_id)
        return query.all()

    def event_answer_stats(self, attempt_names: list[str]) -> tuple[int, int]:
        """Return (total_answers, correct_answers) for the given event attempts."""
        if not attempt_names:
            return (0, 0)
        total, correct = (
            db.session.query(
                func.count(EventAttemptAnswer.id),
                func.coalesce(
                    func.sum(
                        case((EventAttemptAnswer.is_correct.is_(True), 1), else_=0)
                    ),
                    0,
                ),
            )
            .join(
                EventAttemptQuestion,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .filter(EventAttemptQuestion.event_attempt_id.in_(attempt_names))
            .one()
        )
        return (int(total or 0), int(correct or 0))

    def event_interactions(self, attempt_names: list[str], school_id: str | None = None):
        if not attempt_names:
            return []
        query = db.session.query(QuestionInteraction).filter(
            QuestionInteraction.kind == "event",
            QuestionInteraction.attempt_name.in_(attempt_names),
        )
        return self._scope(query, school_id).all()

    def event_question_ids(self, event_name: str) -> list[str]:
        rows = (
            db.session.query(EventQuestion.question_id)
            .filter(EventQuestion.event_id == event_name)
            .order_by(EventQuestion.idx.asc())
            .all()
        )
        return [row[0] for row in rows]

    # --- student-level aggregation ---------------------------------------

    def scoped_students(self, school_id: str | None = None):
        query = db.session.query(Student)
        if school_id is not None:
            query = query.filter(Student.school_id == school_id)
        return query.all()

    def get_student(self, user_id: str, school_id: str | None = None):
        query = db.session.query(Student).filter(Student.user_id == user_id)
        if school_id is not None:
            query = query.filter(Student.school_id == school_id)
        return query.one_or_none()

    def interactions_by_user(self, user_ids: list[str], school_id: str | None = None):
        if not user_ids:
            return {}
        query = db.session.query(QuestionInteraction).filter(
            QuestionInteraction.user_id.in_(user_ids)
        )
        if school_id is not None:
            query = query.filter(QuestionInteraction.school_id == school_id)
        out: dict[str, list[QuestionInteraction]] = defaultdict(list)
        for row in query.all():
            out[row.user_id].append(row)
        return out

    def attempt_counts_by_user(self, user_ids: list[str]) -> dict[str, tuple[int, int]]:
        if not user_ids:
            return {}
        practice = dict(
            db.session.query(Practice.student_id, func.count(Practice.id))
            .filter(Practice.student_id.in_(user_ids))
            .group_by(Practice.student_id)
            .all()
        )
        event = dict(
            db.session.query(EventAttempt.student_id, func.count(EventAttempt.id))
            .filter(EventAttempt.student_id.in_(user_ids))
            .group_by(EventAttempt.student_id)
            .all()
        )
        return {
            str(uid): (int(practice.get(uid, 0)), int(event.get(uid, 0))) for uid in user_ids
        }

    def answer_stats_by_user(self, user_ids: list[str]) -> dict[str, list[int]]:
        if not user_ids:
            return {}
        out: dict[str, list[int]] = {}
        rows = (
            db.session.query(
                Practice.student_id,
                func.count(PracticeAnswer.id),
                func.coalesce(
                    func.sum(case((PracticeAnswer.is_correct.is_(True), 1), else_=0)), 0
                ),
            )
            .join(Practice, PracticeAnswer.practice_id == Practice.name)
            .filter(Practice.student_id.in_(user_ids))
            .group_by(Practice.student_id)
            .all()
        )
        for uid, total, correct in rows:
            agg = out.setdefault(str(uid), [0, 0])
            agg[0] += int(total)
            agg[1] += int(correct)
        rows = (
            db.session.query(
                EventAttempt.student_id,
                func.count(EventAttemptAnswer.id),
                func.coalesce(
                    func.sum(case((EventAttemptAnswer.is_correct.is_(True), 1), else_=0)), 0
                ),
            )
            .join(
                EventAttemptQuestion,
                EventAttemptAnswer.event_attempt_question_id == EventAttemptQuestion.id,
            )
            .join(EventAttempt, EventAttemptQuestion.event_attempt_id == EventAttempt.name)
            .filter(EventAttempt.student_id.in_(user_ids))
            .group_by(EventAttempt.student_id)
            .all()
        )
        for uid, total, correct in rows:
            agg = out.setdefault(str(uid), [0, 0])
            agg[0] += int(total)
            agg[1] += int(correct)
        return out

    def student_attempts(self, user_id: str):
        """Return (practice, event) attempt rows (name, created_at) for a student."""
        practice = (
            db.session.query(Practice.name, Practice.created_at)
            .filter(Practice.student_id == user_id)
            .all()
        )
        event = (
            db.session.query(EventAttempt.name, EventAttempt.created_at)
            .filter(EventAttempt.student_id == user_id)
            .all()
        )
        return practice, event


__all__ = ["InteractionRepository"]
