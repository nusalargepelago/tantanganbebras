"""Insights business logic — ingest upsert and read-side aggregates."""
from __future__ import annotations

import html
import itertools
import math
import re
from collections import defaultdict
from statistics import mean

from sqlalchemy import func

from app.auth.models import User
from app.event.models import Event, EventAttempt, EventAttemptQuestion
from app.insights.models import QuestionInteraction
from app.insights.repositories import InteractionRepository
from app.practice.models import Practice, PracticeQuestion
from app.question.models import Question
from app.student.models import Student
from framework.base import ServiceBase
from framework.exceptions import NotFound, ValidationFailed
from framework.extensions import db

RAPID_GUESS_MS = 4000
BLOCK_TOKEN_RE = re.compile(r"(\d+)(?:#([0-9a-z]+))?")
OVERLOAD_MIN_ATTEMPTS = 5
OVERLOAD_DWELL_FACTOR = 1.25
OVERLOAD_ACCURACY = 50.0
OVERLOAD_READERSHIP = 0.7
RAPID_GUESS_FLAG_PCT = 40.0
FLIP_FLOP_FLAG_PCT = 30.0

__all__ = ["InsightsService"]


def _percentile(sorted_values: list[int], fraction: float) -> int | None:
    """Linear-interpolation percentile over a pre-sorted list (0..1)."""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return int(sorted_values[0])
    position = (len(sorted_values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return int(sorted_values[int(position)])
    span = position - lower
    return int(round(sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * span))


_TAG_RE = re.compile(r"<[^>]+>")


def _block_tokens(raw: str | None) -> list[tuple[str, str]]:
    """Parse ``index#fingerprint`` tokens; plain indices are the legacy form."""
    tokens: list[tuple[str, str]] = []
    for part in (raw or "").split(","):
        match = BLOCK_TOKEN_RE.fullmatch(part.strip())
        if match:
            tokens.append((match.group(1), match.group(2) or ""))
    return tokens


def _word_count(question: Question) -> int:
    """Approximate reading load: words in the stem, description and options."""
    parts = [
        question.question or "",
        question.description or "",
        question.option_a or "",
        question.option_b or "",
        question.option_c or "",
        question.option_d or "",
    ]
    text = _TAG_RE.sub(" ", " ".join(parts))
    text = html.unescape(text)
    return sum(1 for token in re.split(r"\s+", text) if token)


class InsightsService(ServiceBase[InteractionRepository]):
    repository_class = InteractionRepository

    # --- writes ----------------------------------------------------------

    def record_interactions(self, dto, *, actor_id: str) -> int:
        if dto.kind == "practice":
            attempt = db.session.query(Practice).filter_by(name=dto.attempt).one_or_none()
        else:
            attempt = db.session.query(EventAttempt).filter_by(name=dto.attempt).one_or_none()
        if attempt is None or attempt.student_id != actor_id:
            raise NotFound("attempt_not_found")

        question_ids = {item.question_id for item in dto.interactions}
        found = {
            name
            for (name,) in db.session.query(Question.name).filter(Question.name.in_(question_ids))
        }
        if question_ids - found:
            raise ValidationFailed("question_not_found")

        if dto.kind == "practice":
            sheet_questions = {
                qid
                for (qid,) in db.session.query(PracticeQuestion.question_id).filter(
                    PracticeQuestion.practice_id == dto.attempt
                )
            }
        else:
            sheet_questions = {
                qid
                for (qid,) in db.session.query(EventAttemptQuestion.question_id).filter(
                    EventAttemptQuestion.event_attempt_id == dto.attempt
                )
            }
        if question_ids - sheet_questions:
            raise ValidationFailed("question_not_in_attempt")

        student = db.session.get(Student, actor_id)
        school_id = student.school_id if student is not None else None

        for item in dto.interactions:
            row = self._repo.find_by_key(dto.kind, dto.attempt, item.question_id)
            if row is None:
                row = QuestionInteraction(
                    kind=dto.kind,
                    attempt_name=dto.attempt,
                    question_id=item.question_id,
                    user_id=actor_id,
                    school_id=school_id,
                )
                self._repo.add(row)
            row.dwell_ms = item.dwell_ms
            row.first_answer_ms = item.first_answer_ms
            row.answer_changes = item.answer_changes
            row.answer_sequence = item.answer_sequence
            row.max_scroll_pct = item.max_scroll_pct
            row.blocks_seen = item.blocks_seen
            row.blocks_total = item.blocks_total
            row.position_in_attempt = item.position_in_attempt
            row.blocks_seen_idx = item.blocks_seen_idx

        self._commit()
        return len(dto.interactions)

    # --- reads -----------------------------------------------------------

    def list_questions(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        difficulty_level: str | None = None,
        sort: str = "attempts",
        page: int = 1,
        per_page: int = 20,
        scope_school_id: str | None = None,
    ) -> tuple[list[dict], int]:
        base = db.session.query(Question)
        if q:
            like = f"%{q}%"
            base = base.filter(Question.name.ilike(like) | Question.question_code.ilike(like))
        if category:
            base = base.filter(Question.category == category)
        if difficulty_level:
            base = base.filter(Question.difficulty_level == difficulty_level)

        if sort == "attempts":
            counts_query = (
                db.session.query(
                    QuestionInteraction.question_id,
                    func.count(QuestionInteraction.id).label("cnt"),
                )
                .filter(
                    QuestionInteraction.school_id == scope_school_id
                    if scope_school_id is not None
                    else QuestionInteraction.school_id.isnot(None)
                )
                .group_by(QuestionInteraction.question_id)
            )
            counts = counts_query.subquery()
            base = base.outerjoin(counts, counts.c.question_id == Question.name).order_by(
                func.coalesce(counts.c.cnt, 0).desc(), Question.name.asc()
            )
        elif sort == "name":
            base = base.order_by(Question.name.asc())
        else:  # "updated" (default)
            base = base.order_by(Question.updated_at.desc(), Question.name.asc())

        total = base.count()
        questions = (
            base.offset((page - 1) * per_page).limit(per_page).all()
        )
        return self._build_rows(questions, scope_school_id), total

    def question_detail(self, name: str, *, scope_school_id: str | None = None) -> dict:
        question = db.session.query(Question).filter(Question.name == name).one_or_none()
        if question is None:
            raise NotFound("question_not_found")
        (row,) = self._build_rows([question], scope_school_id)
        names = [question.name]
        attempts = self._repo.attempt_names(names, scope_school_id)

        distractor = {"A": 0, "B": 0, "C": 0, "D": 0}
        for kind in ("practice", "event"):
            for _, answer in self._repo.final_answers(kind, names, attempts[kind]):
                if answer in distractor:
                    distractor[answer] += 1

        interactions = self._repo.rows_for_questions(names, scope_school_id)
        buckets = {"lt5s": 0, "s5to15": 0, "s15to30": 0, "s30to60": 0, "gte60s": 0}
        scroll_buckets = {"lt25": 0, "25to50": 0, "50to75": 0, "gte75": 0}
        readership = {"full": 0, "most": 0, "half": 0, "some": 0, "none": 0}
        seen_vals: list[int] = []
        total_vals: list[int] = []
        scroll_vals: list[int] = []
        for interaction in interactions:
            dwell = interaction.dwell_ms or 0
            if dwell < 5000:
                buckets["lt5s"] += 1
            elif dwell < 15000:
                buckets["s5to15"] += 1
            elif dwell < 30000:
                buckets["s15to30"] += 1
            elif dwell < 60000:
                buckets["s30to60"] += 1
            else:
                buckets["gte60s"] += 1

            pct = interaction.max_scroll_pct
            if pct is not None:
                scroll_vals.append(pct)
                if pct < 25:
                    scroll_buckets["lt25"] += 1
                elif pct < 50:
                    scroll_buckets["25to50"] += 1
                elif pct < 75:
                    scroll_buckets["50to75"] += 1
                else:
                    scroll_buckets["gte75"] += 1

            if interaction.blocks_seen is not None:
                seen_vals.append(interaction.blocks_seen)
            if interaction.blocks_total:
                total_vals.append(interaction.blocks_total)
                ratio = (interaction.blocks_seen or 0) / interaction.blocks_total
                if ratio >= 1.0:
                    readership["full"] += 1
                elif ratio >= 0.75:
                    readership["most"] += 1
                elif ratio >= 0.5:
                    readership["half"] += 1
                elif ratio > 0:
                    readership["some"] += 1
                else:
                    readership["none"] += 1

        block_rows: list[tuple[QuestionInteraction, list[tuple[str, str]]]] = []
        block_versions: dict[str, int] = {}
        for interaction in interactions:
            tokens = _block_tokens(interaction.blocks_seen_idx)
            if not tokens:
                continue
            version = tokens[0][1]
            block_versions[version] = block_versions.get(version, 0) + 1
            block_rows.append((interaction, tokens))
        block_version = max(block_versions, key=block_versions.get) if block_versions else ""

        heatmap: dict[str, int] = {}
        version_totals: list[int] = []
        for interaction, tokens in block_rows:
            if tokens[0][1] != block_version:
                continue
            if interaction.blocks_total:
                version_totals.append(interaction.blocks_total)
            for index, version in tokens:
                if version == block_version:
                    heatmap[index] = heatmap.get(index, 0) + 1

        row["distractor"] = distractor
        row["dwellBuckets"] = buckets
        row["avgScrollPct"] = round(mean(scroll_vals)) if scroll_vals else None
        row["scrollDepthBuckets"] = scroll_buckets
        row["readershipBuckets"] = readership
        row["avgBlocksSeen"] = round(mean(seen_vals)) if seen_vals else None
        row["avgBlocksTotal"] = round(mean(total_vals)) if total_vals else None
        row["blockHeatmap"] = {k: heatmap[k] for k in sorted(heatmap, key=int)}
        row["blockCount"] = max(version_totals) if version_totals else None
        return row

    # --- event-level reads ------------------------------------------------

    def list_events(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        sort: str = "attempts",
        page: int = 1,
        per_page: int = 20,
        scope_school_id: str | None = None,
    ) -> tuple[list[dict], int]:
        base = db.session.query(Event)
        if scope_school_id is not None:
            allowed = self._repo.scoped_event_names(scope_school_id)
            if not allowed:
                return [], 0
            base = base.filter(Event.name.in_(allowed))
        if q:
            like = f"%{q}%"
            base = base.filter(Event.name.ilike(like) | Event.event_name.ilike(like))
        if category:
            base = base.filter(Event.category == category)

        if sort == "updated":
            base = base.order_by(Event.updated_at.desc(), Event.name.asc())
        elif sort == "name":
            base = base.order_by(Event.name.asc())
        else:  # "attempts" (default)
            counts = db.session.query(
                EventAttempt.event_id, func.count(EventAttempt.id).label("cnt")
            )
            if scope_school_id is not None:
                counts = counts.join(
                    Student, Student.user_id == EventAttempt.student_id
                ).filter(Student.school_id == scope_school_id)
            counts = counts.group_by(EventAttempt.event_id).subquery()
            base = base.outerjoin(counts, counts.c.event_id == Event.name).order_by(
                func.coalesce(counts.c.cnt, 0).desc(), Event.name.asc()
            )

        total = base.count()
        events = (
            base.offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        rows = [
            self._event_metrics(
                event,
                self._repo.event_attempts(event.name, scope_school_id),
                scope_school_id,
            )
            for event in events
        ]
        return rows, total

    def event_detail(self, name: str, *, scope_school_id: str | None = None) -> dict:
        event = db.session.query(Event).filter(Event.name == name).one_or_none()
        if event is None:
            raise NotFound("event_not_found")
        attempts = self._repo.event_attempts(event.name, scope_school_id)
        row = self._event_metrics(event, attempts, scope_school_id)

        attempt_names = [a.name for a in attempts]
        qids = self._repo.event_question_ids(event.name)
        interactions = self._repo.event_interactions(attempt_names, scope_school_id)

        correctness: dict[str, tuple[int, int]] = {}
        if qids and attempt_names:
            for qid, (total, correct) in self._repo.answer_stats(
                "event", qids, set(attempt_names)
            ).items():
                correctness[qid] = (total, correct)

        dwell_by_q: dict[str, list[int]] = defaultdict(list)
        for interaction in interactions:
            dwell_by_q[interaction.question_id].append(interaction.dwell_ms)

        meta = (
            {
                q.name: q
                for q in db.session.query(Question).filter(Question.name.in_(qids)).all()
            }
            if qids
            else {}
        )

        questions = []
        for qid in qids:
            total, correct = correctness.get(qid, (0, 0))
            dwells = dwell_by_q.get(qid, [])
            info = meta.get(qid)
            questions.append(
                {
                    "questionId": qid,
                    "questionCode": info.question_code if info else qid,
                    "accuracyPct": round(100 * correct / total, 1) if total else None,
                    "avgDwellMs": round(mean(dwells)) if dwells else None,
                }
            )
        row["questions"] = questions

        unfinished = {a.name for a in attempts if a.finished_at is None}
        per_attempt: dict[str, list[QuestionInteraction]] = defaultdict(list)
        for interaction in interactions:
            if interaction.attempt_name in unfinished:
                per_attempt[interaction.attempt_name].append(interaction)
        dropoff: dict[int, int] = defaultdict(int)
        for rows in per_attempt.values():
            last = max(rows, key=lambda r: (r.updated_at or r.created_at))
            if last.position_in_attempt is not None:
                dropoff[last.position_in_attempt] += 1
        row["dropOffByPosition"] = {str(k): dropoff[k] for k in sorted(dropoff)}
        return row

    def _event_metrics(
        self,
        event: Event,
        attempts: list[EventAttempt],
        scope_school_id: str | None,
    ) -> dict:
        names = [a.name for a in attempts]
        n = len(attempts)
        finished = sum(1 for a in attempts if a.finished_at is not None)
        scores = [a.score for a in attempts if a.score is not None]
        total, correct = self._repo.event_answer_stats(names)
        interactions = self._repo.event_interactions(names, scope_school_id)
        answered = [it for it in interactions if it.first_answer_ms is not None]
        rapid = (
            round(
                100 * sum(1 for it in answered if it.dwell_ms < RAPID_GUESS_MS) / len(answered),
                1,
            )
            if answered
            else None
        )
        avg_dwell = round(mean(it.dwell_ms for it in interactions)) if interactions else None
        accuracy = round(100 * correct / total, 1) if total else None
        completion = round(100 * finished / n, 1) if n else None
        avg_score = round(mean(scores), 1) if scores else None

        flags: list[str] = []
        if n >= OVERLOAD_MIN_ATTEMPTS:
            if accuracy is not None and accuracy < OVERLOAD_ACCURACY:
                flags.append("hard_content")
            if rapid is not None and rapid >= RAPID_GUESS_FLAG_PCT:
                flags.append("time_pressure")
            if completion is not None and completion < 60:
                flags.append("high_dropout")

        return {
            "name": event.name,
            "eventName": event.event_name,
            "category": event.category,
            "timeLimit": event.time_limit,
            "eventDeadline": event.event_deadline.isoformat() if event.event_deadline else None,
            "attempts": n,
            "completionPct": completion,
            "avgScore": avg_score,
            "accuracyPct": accuracy,
            "avgDwellMs": avg_dwell,
            "rapidGuessPct": rapid,
            "flags": flags,
            "overload": bool(flags),
        }

    # --- student-level reads ---------------------------------------------

    def list_students(
        self,
        *,
        q: str | None = None,
        school_id: str | None = None,
        sort: str = "attempts",
        page: int = 1,
        per_page: int = 20,
        scope_school_id: str | None = None,
    ) -> tuple[list[dict], int]:
        school = scope_school_id if scope_school_id is not None else school_id
        base = db.session.query(Student)
        if school is not None:
            base = base.filter(Student.school_id == school)
        if q:
            like = f"%{q}%"
            base = base.filter(
                Student.user.has(User.full_name.ilike(like))
                | Student.user.has(User.email.ilike(like))
            )

        if sort == "updated":
            base = base.order_by(Student.updated_at.desc(), Student.user_id.asc())
        elif sort == "name":
            base = base.join(User, Student.user_id == User.id).order_by(
                User.full_name.asc(), Student.user_id.asc()
            )
        else:  # "attempts" (default)
            practice = (
                db.session.query(
                    Practice.student_id.label("sid"),
                    func.count(Practice.id).label("cnt"),
                )
                .group_by(Practice.student_id)
                .subquery()
            )
            event = (
                db.session.query(
                    EventAttempt.student_id.label("sid"),
                    func.count(EventAttempt.id).label("cnt"),
                )
                .group_by(EventAttempt.student_id)
                .subquery()
            )
            base = base.outerjoin(practice, practice.c.sid == Student.user_id).outerjoin(
                event, event.c.sid == Student.user_id
            )
            base = base.order_by(
                (
                    func.coalesce(practice.c.cnt, 0) + func.coalesce(event.c.cnt, 0)
                ).desc(),
                Student.user_id.asc(),
            )

        total = base.count()
        students = (
            base.offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        user_ids = [s.user_id for s in students]
        interactions = self._repo.interactions_by_user(user_ids, school)
        counts = self._repo.attempt_counts_by_user(user_ids)
        stats = self._repo.answer_stats_by_user(user_ids)
        rows = [
            self._student_row(
                student,
                interactions.get(student.user_id, []),
                counts.get(student.user_id, (0, 0)),
                stats.get(student.user_id, [0, 0]),
            )
            for student in students
        ]
        return rows, total

    def student_detail(self, user_id: str, *, scope_school_id: str | None = None) -> dict:
        student = self._repo.get_student(user_id, scope_school_id)
        if student is None:
            raise NotFound("student_not_found")

        interactions = self._repo.interactions_by_user([user_id], scope_school_id).get(
            user_id, []
        )
        practice_attempts, event_attempts = self._repo.student_attempts(user_id)
        stats = self._repo.answer_stats_by_user([user_id]).get(user_id, [0, 0])
        row = self._student_row(
            student,
            interactions,
            (len(practice_attempts), len(event_attempts)),
            stats,
        )

        qids = sorted({it.question_id for it in interactions})
        dwell_by_q: dict[str, list[int]] = defaultdict(list)
        for interaction in interactions:
            dwell_by_q[interaction.question_id].append(interaction.dwell_ms)

        practice_names = {name for name, _ in practice_attempts}
        event_names = {name for name, _ in event_attempts}
        correctness: dict[str, list[int]] = {}
        if qids:
            for kind, names in (("practice", practice_names), ("event", event_names)):
                if not names:
                    continue
                for qid, (total, correct) in self._repo.answer_stats(
                    kind, qids, names
                ).items():
                    agg = correctness.setdefault(qid, [0, 0])
                    agg[0] += total
                    agg[1] += correct

        meta = (
            {
                q.name: q
                for q in db.session.query(Question).filter(Question.name.in_(qids)).all()
            }
            if qids
            else {}
        )
        questions = []
        for qid in qids:
            total, correct = correctness.get(qid, (0, 0))
            dwells = dwell_by_q.get(qid, [])
            info = meta.get(qid)
            questions.append(
                {
                    "questionId": qid,
                    "questionCode": info.question_code if info else qid,
                    "accuracyPct": round(100 * correct / total, 1) if total else None,
                    "avgDwellMs": round(mean(dwells)) if dwells else None,
                }
            )
        questions.sort(
            key=lambda q: (
                q["accuracyPct"] is None,
                q["accuracyPct"] if q["accuracyPct"] is not None else 0,
            )
        )
        row["questions"] = questions
        row["strugglingCount"] = sum(
            1 for q in questions if q["accuracyPct"] is not None and q["accuracyPct"] < 50
        )

        # Trend: accuracy of the first vs second half of the student's attempts.
        ordered = sorted(
            [(name, created) for name, created in practice_attempts],
            key=lambda item: (item[1] is None, item[1]),
        ) + sorted(
            [(name, created) for name, created in event_attempts],
            key=lambda item: (item[1] is None, item[1]),
        )
        ordered.sort(key=lambda item: (item[1] is None, item[1]))
        mid = len(ordered) // 2
        first_half = self._slice_accuracy(ordered[:mid], qids, practice_names, event_names)
        second_half = self._slice_accuracy(ordered[mid:], qids, practice_names, event_names)
        row["firstHalfAccuracyPct"] = first_half
        row["secondHalfAccuracyPct"] = second_half
        if first_half is not None and second_half is not None:
            if second_half > first_half + 5:
                row["trend"] = "improving"
            elif second_half < first_half - 5:
                row["trend"] = "declining"
            else:
                row["trend"] = "stable"
        else:
            row["trend"] = "stable"
        return row

    def _slice_accuracy(
        self,
        attempts: list[tuple[str, object]],
        qids: list[str],
        practice_names: set[str],
        event_names: set[str],
    ) -> float | None:
        practice = {name for name, _ in attempts if name in practice_names}
        event = {name for name, _ in attempts if name in event_names}
        total = correct = 0
        for kind, names in (("practice", practice), ("event", event)):
            if not names or not qids:
                continue
            for _qid, (t, c) in self._repo.answer_stats(kind, qids, names).items():
                total += t
                correct += c
        return round(100 * correct / total, 1) if total else None

    def _student_row(
        self,
        student: Student,
        interactions: list[QuestionInteraction],
        counts: tuple[int, int],
        stats: list[int],
    ) -> dict:
        practice_count, event_count = counts
        attempts = practice_count + event_count
        total, correct = stats
        accuracy = round(100 * correct / total, 1) if total else None
        avg_dwell = round(mean(it.dwell_ms for it in interactions)) if interactions else None

        flags: list[str] = []
        if attempts >= 3 and accuracy is not None and accuracy < 50:
            flags.append("needs_support")

        user = student.user
        return {
            "userId": student.user_id,
            "name": user.full_name or user.email,
            "email": user.email,
            "schoolId": student.school_id,
            "schoolName": student.school.name if student.school else None,
            "category": student.category,
            "status": student.status,
            "attempts": attempts,
            "accuracyPct": accuracy,
            "avgDwellMs": avg_dwell,
            "flags": flags,
            "overload": bool(flags),
        }

    # --- aggregate internals ----------------------------------------------

    def _build_rows(self, questions: list[Question], scope_school_id: str | None) -> list[dict]:
        names = [q.name for q in questions]
        if not names:
            return []

        interactions = self._repo.rows_for_questions(names, scope_school_id)
        by_question: dict[str, list[QuestionInteraction]] = defaultdict(list)
        for row in interactions:
            by_question[row.question_id].append(row)

        attempts = self._repo.attempt_names(names, scope_school_id)

        correctness: dict[str, list[int]] = {}
        for kind in ("practice", "event"):
            for qid, (total, correct) in self._repo.answer_stats(
                kind, names, attempts[kind]
            ).items():
                agg = correctness.setdefault(qid, [0, 0])
                agg[0] += total
                agg[1] += correct

        correctness_by_attempt: dict[tuple[str, str], bool] = {}
        for kind in ("practice", "event"):
            correctness_by_attempt.update(
                self._repo.correctness_by_attempt(kind, names, attempts[kind])
            )

        unfinished = {
            kind: self._repo.unfinished_attempts(kind, attempts[kind]) for kind in attempts
        }
        dropoff = defaultdict(int)
        per_attempt: dict[tuple[str, str], list[QuestionInteraction]] = defaultdict(list)
        for row in interactions:
            if row.attempt_name in unfinished.get(row.kind, set()):
                per_attempt[(row.kind, row.attempt_name)].append(row)
        for rows in per_attempt.values():
            last = max(rows, key=lambda r: (r.updated_at or r.created_at))
            dropoff[last.question_id] += 1

        correct_map = {
            q.name: (q.correct_answer or "").strip().upper()
            for q in questions
        }

        baseline_dwell = self._repo.global_avg_dwell(scope_school_id)

        dwell_pairs: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
        for kind in ("practice", "event"):
            for qid, letter, dwell in self._repo.dwell_by_option(kind, names, attempts[kind]):
                dwell_pairs[qid][letter].append(dwell)
        option_dwell: dict[str, dict[str, int]] = {
            qid: {letter: round(mean(vals)) for letter, vals in by_letter.items() if vals}
            for qid, by_letter in dwell_pairs.items()
        }

        rows: list[dict] = []
        for question in questions:
            question_rows = by_question.get(question.name, [])
            row = self._metrics(
                question,
                question_rows,
                correctness.get(question.name),
                correct_map.get(question.name, ""),
                dropoff.get(question.name, 0),
                baseline_dwell,
                correctness_by_attempt,
            )
            words = _word_count(question)
            row["wordCount"] = words
            scroll_vals = [
                r.max_scroll_pct for r in question_rows if r.max_scroll_pct is not None
            ]
            row["avgScrollPct"] = round(mean(scroll_vals)) if scroll_vals else None
            avg_dwell = row.get("avgDwellMs")
            row["avgDwellPer100Words"] = (
                round(avg_dwell * 100 / words) if avg_dwell is not None and words else None
            )
            row["optionDwell"] = option_dwell.get(question.name, {})
            rows.append(row)
        return rows

    def _metrics(
        self,
        question: Question,
        rows: list[QuestionInteraction],
        correctness: list[int] | None,
        correct_answer: str,
        abandoned_last: int,
        baseline_dwell: float | None,
        correctness_by_attempt: dict[tuple[str, str], bool],
    ) -> dict:
        attempts = len(rows)
        avg_dwell = round(mean(r.dwell_ms for r in rows)) if rows else None
        answered = [r for r in rows if r.first_answer_ms is not None]
        avg_first = (
            round(mean(r.first_answer_ms for r in answered)) if answered else None
        )
        rapid = (
            round(
                100 * sum(1 for r in answered if r.dwell_ms < RAPID_GUESS_MS) / len(answered),
                1,
            )
            if answered
            else None
        )

        flip_rows = 0
        transition_rows = 0
        if correct_answer:
            for row in rows:
                seq = [part.strip().upper() for part in (row.answer_sequence or "").split(">")]
                seq = [part for part in seq if part]
                if len(seq) < 2:
                    continue
                transitions = list(itertools.pairwise(seq))
                transition_rows += 1
                if any(a == correct_answer and b != correct_answer for a, b in transitions):
                    flip_rows += 1
        flip_flop = round(100 * flip_rows / transition_rows, 1) if transition_rows else None

        ratios = [
            r.blocks_seen / r.blocks_total
            for r in rows
            if r.blocks_seen is not None and r.blocks_total
        ]
        readership = round(mean(ratios), 2) if ratios else None

        # Split dwell by correctness and reading vs deliberation time.
        correct_dwell: list[int] = []
        wrong_dwell: list[int] = []
        deliberation: list[int] = []
        for r in rows:
            is_correct = correctness_by_attempt.get((r.attempt_name, r.question_id))
            if is_correct is True:
                correct_dwell.append(r.dwell_ms)
            elif is_correct is False:
                wrong_dwell.append(r.dwell_ms)
            if r.first_answer_ms is not None and r.dwell_ms > r.first_answer_ms:
                deliberation.append(r.dwell_ms - r.first_answer_ms)

        dwell_values = sorted(r.dwell_ms for r in rows)

        answered_total, correct = (correctness or [0, 0])
        accuracy = round(100 * correct / answered_total, 1) if answered_total else None

        drop_off = round(100 * abandoned_last / attempts, 1) if attempts else None

        # Multi-label cognitive-load flags (Phase 5). Each maps to a distinct
        # remediation: content difficulty vs presentation vs misconception.
        flags: list[str] = []
        if attempts >= OVERLOAD_MIN_ATTEMPTS:
            slow = (
                avg_dwell is not None
                and baseline_dwell
                and avg_dwell >= baseline_dwell * OVERLOAD_DWELL_FACTOR
            )
            low_accuracy = accuracy is not None and accuracy < OVERLOAD_ACCURACY
            low_readership = readership is not None and readership < OVERLOAD_READERSHIP
            high_rapid = rapid is not None and rapid >= RAPID_GUESS_FLAG_PCT
            high_flip = flip_flop is not None and flip_flop >= FLIP_FLOP_FLAG_PCT
            if slow and low_accuracy:
                flags.append("hard_content")
            if low_readership or high_rapid:
                flags.append("poor_readability")
            if high_flip:
                flags.append("misconception")
        overload = bool(flags)

        return {
            "name": question.name,
            "questionCode": question.question_code,
            "category": question.category,
            "difficultyLevel": question.difficulty_level,
            "attempts": attempts,
            "avgDwellMs": avg_dwell,
            "avgDwellCorrectMs": round(mean(correct_dwell)) if correct_dwell else None,
            "avgDwellWrongMs": round(mean(wrong_dwell)) if wrong_dwell else None,
            "avgFirstAnswerMs": avg_first,
            "avgDeliberationMs": round(mean(deliberation)) if deliberation else None,
            "dwellP50Ms": _percentile(dwell_values, 0.50),
            "dwellP90Ms": _percentile(dwell_values, 0.90),
            "accuracyPct": accuracy,
            "rapidGuessPct": rapid,
            "flipFlopPct": flip_flop,
            "dropOffPct": drop_off,
            "blockReadership": readership,
            "overload": overload,
            "flags": flags,
        }
