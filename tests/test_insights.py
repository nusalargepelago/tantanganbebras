from __future__ import annotations

import pytest
from conftest import (
    TEST_SCHOOL_ID,
    TEST_SCHOOL_SD_ID,
    csrf_client,
)

MC = {
    "questionType": "Multiple Choice",
    "optionA": "Right",
    "optionB": "Wrong1",
    "optionC": "Wrong2",
    "optionD": "Wrong3",
    "correctAnswer": "a",
    "category": "cub",
    "difficultyLevel": "Easy",
    "status": "Active",
}

STUDENT = {
    "firstName": "Budi",
    "lastName": "Santoso",
    "email": "budi@example.test",
    "username": "budi",
    "password": "Siswa!234",
    "category": "cub",
}


def _make_questions(admin, n=10, **overrides):
    for i in range(n):
        payload = {
            **MC,
            "questionCode": f"Q{i:03d}",
            "question": f"Question {i}?",
            "description": f"Context {i}",
            **overrides,
        }
        response = admin.post("/api/v1/question", json=payload)
        assert response.status_code == 201, response.get_json()


def _student(app, **overrides):
    client = csrf_client(app)
    payload = {**STUDENT, **overrides}
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": payload["email"],
            "username": payload["username"],
            "password": payload["password"],
            "fullName": f"{payload['firstName']} {payload['lastName']}",
        },
    )
    assert response.status_code == 201, response.get_json()
    response = client.post(
        "/api/v1/onboarding/student",
        json={
            "firstName": payload["firstName"],
            "lastName": payload["lastName"],
            "category": payload["category"],
            "schoolId": payload.get("schoolId", TEST_SCHOOL_ID),
        },
    )
    assert response.status_code == 201, response.get_json()
    return client


@pytest.fixture()
def teacher(app, teacher):
    """The teacher fixture, granted the Insights role used by this module's tests."""
    from app.auth.models import INSIGHTS_ROLE, Role, User
    from framework.extensions import db

    with app.app_context():
        user = db.session.query(User).filter_by(username="teacher").one()
        role = db.session.query(Role).filter_by(name=INSIGHTS_ROLE).one()
        if role not in user.roles:
            user.roles.append(role)
            db.session.commit()
    return teacher


def _create_practice(student):
    response = student.post("/api/v1/student/practice/create")
    assert response.status_code == 201, response.get_json()
    return response.get_json()["name"]


def _sheet_questions(student):
    body = student.get("/api/v1/student/practice/start").get_json()
    return body["questions"], body["practice"]["name"]


def _ingest(student, attempt, interactions):
    return student.post(
        "/api/v1/insights/interactions",
        json={"kind": "practice", "attempt": attempt, "interactions": interactions},
    )


def _store_all(student, practice_name, answers_by_qid):
    answers = [{"questionId": qid, "answer": ans} for qid, ans in answers_by_qid.items()]
    return student.post(
        "/api/v1/student/practice/store",
        json={"practiceName": practice_name, "answers": answers},
    )


def test_ingest_requires_login(client):
    response = client.post("/api/v1/insights/interactions", json={})
    assert response.status_code == 401


def test_ingest_unknown_question_rejected(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    response = _ingest(
        student,
        attempt,
        [{"questionId": "Q-does-not-exist", "dwellMs": 1000}],
    )
    assert response.status_code == 400
    assert response.get_json() == {"message": "question_not_found"}


def test_ingest_wrong_owner_rejected(app, admin):
    _make_questions(admin)
    student = _student(app)
    other = _student(
        app, email="other@example.test", username="other",
        schoolId=TEST_SCHOOL_SD_ID,
    )
    attempt = _create_practice(student)
    questions, _ = _sheet_questions(student)
    response = _ingest(
        other,
        attempt,
        [{"questionId": questions[0]["questionId"], "dwellMs": 1000}],
    )
    assert response.status_code == 404
    assert response.get_json() == {"message": "attempt_not_found"}


def test_ingest_upserts_single_row_per_question(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, _ = _sheet_questions(student)
    qid = questions[0]["questionId"]

    first = _ingest(student, attempt, [{"questionId": qid, "dwellMs": 1000, "answerChanges": 0}])
    assert first.status_code == 204
    second = _ingest(
        student,
        attempt,
        [{"questionId": qid, "dwellMs": 9000, "answerChanges": 2, "answerSequence": "A>B"}],
    )
    assert second.status_code == 204

    with app.app_context():
        from app.insights.models import QuestionInteraction
        from framework.extensions import db

        rows = (
            db.session.query(QuestionInteraction)
            .filter_by(attempt_name=attempt, question_id=qid)
            .all()
        )
        assert len(rows) == 1
        assert rows[0].dwell_ms == 9000
        assert rows[0].answer_changes == 2
        assert rows[0].answer_sequence == "A>B"


INSIGHTS_READ_ENDPOINTS = (
    "/api/v1/insights/questions",
    "/api/v1/insights/questions/Q000",
    "/api/v1/insights/events",
    "/api/v1/insights/events/evt-x",
    "/api/v1/insights/students",
    "/api/v1/insights/students/none",
)


def test_insights_forbidden_for_students(app, admin):
    _make_questions(admin)
    student = _student(app)
    response = student.get("/api/v1/insights/questions")
    assert response.status_code == 403
    response = student.get("/api/v1/insights/questions/Q000")
    assert response.status_code == 403


@pytest.mark.parametrize("path", INSIGHTS_READ_ENDPOINTS)
def test_insights_read_endpoints_require_role(app, admin, member, path):
    response = member.get(path)
    assert response.status_code == 403
    assert response.get_json() == {"message": "insights_not_allowed"}


@pytest.mark.parametrize("path", INSIGHTS_READ_ENDPOINTS)
def test_insights_read_endpoints_require_role_for_teacher(app, admin, teacher, path):
    users = admin.get("/api/v1/account/users").get_json()["items"]
    teacher_id = next(u["id"] for u in users if u["username"] == "teacher")
    revoked = admin.patch(
        f"/api/v1/account/users/{teacher_id}", json={"roleNames": ["Teacher"]}
    )
    assert revoked.status_code == 200

    response = teacher.get(path)
    assert response.status_code == 403
    assert response.get_json() == {"message": "insights_not_allowed"}

    granted = admin.patch(
        f"/api/v1/account/users/{teacher_id}",
        json={"roleNames": ["Teacher", "Insights"]},
    )
    assert granted.status_code == 200


def test_insights_teacher_scoped_to_own_school(app, admin, teacher):
    _make_questions(admin)
    own = _student(app)  # TEST_SCHOOL_ID (same as teacher)
    other = _student(
        app, email="otis@example.test", username="otis", schoolId=TEST_SCHOOL_SD_ID
    )

    attempt = _create_practice(own)
    own_questions, _ = _sheet_questions(own)
    qid0 = own_questions[0]["questionId"]
    _ingest(own, attempt, [{"questionId": qid0, "dwellMs": 5000}])
    _store_all(own, attempt, {q["questionId"]: "a" for q in own_questions})

    other_attempt = _create_practice(other)
    other_questions, _ = _sheet_questions(other)
    assert {q["questionId"] for q in other_questions} == {
        q["questionId"] for q in own_questions
    }
    _ingest(other, other_attempt, [{"questionId": qid0, "dwellMs": 5000}])
    _store_all(other, other_attempt, {q["questionId"]: "a" for q in other_questions})

    body = teacher.get("/api/v1/insights/questions").get_json()
    assert body["total"] >= 10
    by_name = {item["name"]: item for item in body["items"]}
    assert by_name[qid0]["attempts"] == 1  # own school only

    body = admin.get("/api/v1/insights/questions").get_json()
    by_name = {item["name"]: item for item in body["items"]}
    assert by_name[qid0]["attempts"] == 2  # both schools


def test_insights_requires_insights_role_for_teacher(app, admin, teacher):
    users = admin.get("/api/v1/account/users").get_json()["items"]
    teacher_id = next(u["id"] for u in users if u["username"] == "teacher")
    revoked = admin.patch(
        f"/api/v1/account/users/{teacher_id}", json={"roleNames": ["Teacher"]}
    )
    assert revoked.status_code == 200

    denied = teacher.get("/api/v1/insights/questions")
    assert denied.status_code == 403
    assert denied.get_json() == {"message": "insights_not_allowed"}

    granted = admin.patch(
        f"/api/v1/account/users/{teacher_id}",
        json={"roleNames": ["Teacher", "Insights"]},
    )
    assert granted.status_code == 200
    assert teacher.get("/api/v1/insights/questions").status_code == 200


def test_cannot_remove_teacher_role_from_teacher(app, admin, teacher):
    users = admin.get("/api/v1/account/users").get_json()["items"]
    teacher_id = next(u["id"] for u in users if u["username"] == "teacher")
    response = admin.patch(
        f"/api/v1/account/users/{teacher_id}", json={"roleNames": ["Insights"]}
    )
    assert response.status_code == 422
    assert response.get_json() == {"message": "teacher_role_required"}


def test_insights_aggregates_accuracy_and_rapid_guess(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    qid0 = questions[0]["questionId"]

    _ingest(
        student,
        attempt,
        [
            {"questionId": q["questionId"], "dwellMs": 2000, "firstAnswerMs": 1500}
            for q in questions
        ],
    )
    _store_all(student, practice_name, {q["questionId"]: "a" for q in questions})

    body = admin.get("/api/v1/insights/questions").get_json()
    by_name = {item["name"]: item for item in body["items"]}
    row = by_name[qid0]
    assert row["attempts"] == 1
    assert row["accuracyPct"] == 100.0
    assert row["rapidGuessPct"] == 100.0
    assert row["avgDwellMs"] == 2000


def test_insights_drop_off_on_abandoned_attempt(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, _ = _sheet_questions(student)
    qid = questions[0]["questionId"]
    _ingest(student, attempt, [{"questionId": qid, "dwellMs": 6000}])
    # never stored -> abandoned

    body = admin.get(f"/api/v1/insights/questions/{qid}").get_json()
    assert body["attempts"] == 1
    assert body["dropOffPct"] == 100.0


def test_insights_flip_flop_from_answer_sequence(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    qid0 = questions[0]["questionId"]

    _ingest(
        student,
        attempt,
        [
            {
                "questionId": questions[0]["questionId"],
                "dwellMs": 8000,
                "answerSequence": "A>B>A",
                "answerChanges": 2,
            }
        ]
        + [{"questionId": q["questionId"], "dwellMs": 8000} for q in questions[1:]],
    )
    _store_all(student, practice_name, {q["questionId"]: "a" for q in questions})

    body = admin.get(f"/api/v1/insights/questions/{qid0}").get_json()
    assert body["flipFlopPct"] == 100.0
    assert body["distractor"] == {"A": 1, "B": 0, "C": 0, "D": 0}
    assert sum(body["dwellBuckets"].values()) == 1


def test_insights_unknown_question_detail_404(app, admin):
    _make_questions(admin)
    response = admin.get("/api/v1/insights/questions/Q-nope")
    assert response.status_code == 404
    assert response.get_json() == {"message": "question_not_found"}


def test_insights_splits_dwell_by_correctness_and_percentiles(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    qid0, qid1 = questions[0]["questionId"], questions[1]["questionId"]

    dwells = {q["questionId"]: 8000 for q in questions}
    dwells[qid0] = 20000
    dwells[qid1] = 4000
    _ingest(
        student,
        attempt,
        [
            {
                "questionId": q["questionId"],
                "dwellMs": dwells[q["questionId"]],
                "firstAnswerMs": 5000 if q["questionId"] == qid0 else 1000,
            }
            for q in questions
        ],
    )
    answers = {q["questionId"]: "a" for q in questions}
    answers[qid1] = "b"  # wrong for qid1
    _store_all(student, practice_name, answers)

    by_name = {
        item["name"]: item
        for item in admin.get("/api/v1/insights/questions").get_json()["items"]
    }

    correct = by_name[qid0]
    assert correct["avgDwellCorrectMs"] == 20000
    assert "avgDwellWrongMs" not in correct
    assert correct["avgDeliberationMs"] == 15000  # 20000 - 5000
    assert correct["dwellP50Ms"] == 20000
    assert correct["dwellP90Ms"] == 20000

    wrong = by_name[qid1]
    assert wrong["avgDwellWrongMs"] == 4000
    assert "avgDwellCorrectMs" not in wrong
    assert wrong["avgDeliberationMs"] == 3000  # 4000 - 1000


def test_global_avg_dwell_excludes_staff_test_mode(app, admin):
    from app.auth.models import User
    from app.insights.models import QuestionInteraction
    from app.insights.repositories import InteractionRepository
    from app.question.models import Question
    from framework.extensions import db

    _make_questions(admin)
    with app.app_context():
        question = db.session.query(Question).first()
        user = db.session.query(User).filter_by(app_role="admin").first()

        def _row(attempt, school_id, dwell):
            return QuestionInteraction(
                kind="practice",
                attempt_name=attempt,
                question_id=question.name,
                user_id=user.id,
                school_id=school_id,
                dwell_ms=dwell,
            )

        db.session.add_all(
            [
                _row("staff-test", None, 60000),
                _row("student-row", TEST_SCHOOL_ID, 10000),
            ]
        )
        db.session.commit()

        repo = InteractionRepository()
        # The unscoped baseline must ignore the school-less staff test-mode row.
        assert repo.global_avg_dwell(None) == 10000
        # ...and so must the per-question population (attempts, dwell, etc.).
        assert len(repo.rows_for_questions([question.name])) == 1
        assert repo.attempt_names([question.name])["practice"] == {"student-row"}


def test_insights_readership_depth_distribution(app, admin):
    from app.auth.models import User
    from app.insights.models import QuestionInteraction
    from app.insights.services import InsightsService
    from app.question.models import Question
    from framework.extensions import db

    _make_questions(admin)
    with app.app_context():
        question = db.session.query(Question).first()
        user = db.session.query(User).filter_by(app_role="admin").first()
        db.session.add_all(
            [
                QuestionInteraction(
                    kind="practice",
                    attempt_name=f"attempt-{i}",
                    question_id=question.name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=3000,
                    blocks_seen=seen,
                    blocks_total=4,
                )
                for i, seen in enumerate([4, 3, 0])
            ]
        )
        db.session.commit()

        detail = InsightsService().question_detail(question.name, scope_school_id=None)
        assert detail["readershipBuckets"] == {
            "full": 1,
            "most": 1,
            "half": 0,
            "some": 0,
            "none": 1,
        }
        assert detail["avgBlocksSeen"] == 2  # (4 + 3 + 0) / 3
        assert detail["avgBlocksTotal"] == 4


def test_insights_dwell_by_option_and_word_count(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    qid0, qid1 = questions[0]["questionId"], questions[1]["questionId"]

    def _dwell(qid):
        if qid == qid0:
            return 12000
        if qid == qid1:
            return 6000
        return 8000

    _ingest(
        student,
        attempt,
        [{"questionId": q["questionId"], "dwellMs": _dwell(q["questionId"])} for q in questions],
    )
    answers = {q["questionId"]: "a" for q in questions}
    answers[qid0] = "b"  # wrong for qid0 -> option B dwell
    _store_all(student, practice_name, answers)

    detail0 = admin.get(f"/api/v1/insights/questions/{qid0}").get_json()
    assert detail0["optionDwell"]["B"] == 12000
    assert detail0["wordCount"] > 0
    assert detail0["avgDwellPer100Words"] == round(
        detail0["avgDwellMs"] * 100 / detail0["wordCount"]
    )

    detail1 = admin.get(f"/api/v1/insights/questions/{qid1}").get_json()
    assert detail1["optionDwell"]["A"] == 6000


def test_insights_block_heatmap_and_position(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, _ = _sheet_questions(student)
    qid0 = questions[0]["questionId"]

    response = _ingest(
        student,
        attempt,
        [
            {
                "questionId": qid0,
                "dwellMs": 3000,
                "blocksSeen": 3,
                "blocksTotal": 4,
                "blocksSeenIdx": "0,1,2",
                "positionInAttempt": 0,
            }
        ],
    )
    assert response.status_code == 204

    detail = admin.get(f"/api/v1/insights/questions/{qid0}").get_json()
    assert detail["blockHeatmap"] == {"0": 1, "1": 1, "2": 1}
    assert detail["blockCount"] == 4

    with app.app_context():
        from app.insights.models import QuestionInteraction
        from framework.extensions import db

        row = (
            db.session.query(QuestionInteraction)
            .filter_by(attempt_name=attempt, question_id=qid0)
            .one()
        )
        assert row.position_in_attempt == 0
        assert row.blocks_seen_idx == "0,1,2"


def test_insights_block_heatmap_uses_majority_block_version(app, admin):
    from app.auth.models import User
    from app.insights.models import QuestionInteraction
    from app.insights.services import InsightsService
    from app.question.models import Question
    from framework.extensions import db

    _make_questions(admin, 1)
    with app.app_context():
        question = db.session.query(Question).first()
        user = db.session.query(User).filter_by(app_role="admin").first()
        db.session.add_all(
            [
                QuestionInteraction(
                    kind="practice",
                    attempt_name=f"v1-{i}",
                    question_id=question.name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=3000,
                    blocks_seen=2,
                    blocks_total=3,
                    blocks_seen_idx="0#abc,1#abc",
                )
                for i in range(3)
            ]
            + [
                QuestionInteraction(
                    kind="practice",
                    attempt_name="v2-0",
                    question_id=question.name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=3000,
                    blocks_seen=2,
                    blocks_total=5,
                    blocks_seen_idx="0#xyz,2#xyz",
                )
            ]
        )
        question_name = question.name
        db.session.commit()

        detail = InsightsService().question_detail(question_name, scope_school_id=None)
        assert detail["blockHeatmap"] == {"0": 3, "1": 3}
        assert detail["blockCount"] == 3


def test_insights_scroll_depth_metrics(app, admin):
    from app.auth.models import User
    from app.insights.models import QuestionInteraction
    from app.insights.services import InsightsService
    from app.question.models import Question
    from framework.extensions import db

    _make_questions(admin, 1)
    with app.app_context():
        question = db.session.query(Question).first()
        question_name = question.name
        user = db.session.query(User).filter_by(app_role="admin").first()
        for i, pct in enumerate([10, 40, 60, 80, 95, None]):
            db.session.add(
                QuestionInteraction(
                    kind="practice",
                    attempt_name=f"scroll-{i}",
                    question_id=question_name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=9000,
                    max_scroll_pct=pct,
                )
            )
        db.session.commit()

        detail = InsightsService().question_detail(question_name, scope_school_id=None)
        assert detail["avgScrollPct"] == 57
        assert detail["scrollDepthBuckets"] == {
            "lt25": 1,
            "25to50": 1,
            "50to75": 1,
            "gte75": 2,
        }


def test_insights_multi_label_flags(app, admin):
    from app.auth.models import User
    from app.insights.models import QuestionInteraction
    from app.insights.services import InsightsService
    from app.question.models import Question
    from framework.extensions import db

    _make_questions(admin)  # every question has correctAnswer "a"
    with app.app_context():
        question = db.session.query(Question).first()
        user = db.session.query(User).filter_by(app_role="admin").first()
        db.session.add_all(
            [
                QuestionInteraction(
                    kind="practice",
                    attempt_name=f"att-{i}",
                    question_id=question.name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=2000,
                    first_answer_ms=1000,
                    answer_sequence="A>B",
                    blocks_seen=0,
                    blocks_total=4,
                    blocks_seen_idx="0",
                )
                for i in range(5)
            ]
        )
        db.session.commit()

        detail = InsightsService().question_detail(question.name, scope_school_id=None)
        # Rapid guessing (100%) + zero readership -> poor_readability.
        assert "poor_readability" in detail["flags"]
        # Correct->wrong flips (100%) -> misconception.
        assert "misconception" in detail["flags"]
        # No stored answers -> accuracy unknown -> hard_content not asserted.
        assert "hard_content" not in detail["flags"]
        assert detail["overload"] is True


def test_insights_event_analytics(app, admin):
    from datetime import UTC, datetime, timedelta

    from app.event.models import (
        Event,
        EventAttempt,
        EventAttemptAnswer,
        EventAttemptQuestion,
        EventQuestion,
    )
    from app.insights.models import QuestionInteraction
    from app.insights.services import InsightsService
    from app.question.models import Question
    from app.student.models import Student
    from framework.extensions import db

    _make_questions(admin)
    _student(app)  # real student owns the attempts (no staff test-mode)
    with app.app_context():
        question = db.session.query(Question).first()
        user = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_ID).first().user
        now = datetime.now(UTC)
        db.session.add(
            Event(
                name="evt-1",
                event_name="Event One",
                category="cub",
                time_limit=60,
                event_deadline=now + timedelta(days=1),
            )
        )
        db.session.flush()
        db.session.add(
            EventQuestion(event_id="evt-1", question_id=question.name, idx=0)
        )

        for i in range(5):
            attempt = EventAttempt(
                name=f"ea-{i}",
                student_id=user.id,
                event_id="evt-1",
                score=50,
                time_limit=100,
                started_at=now,
                finished_at=now if i < 4 else None,
            )
            db.session.add(attempt)
            db.session.flush()
            aq = EventAttemptQuestion(
                event_attempt_id=attempt.name, question_id=question.name, idx=0
            )
            db.session.add(aq)
            db.session.flush()
            db.session.add(
                EventAttemptAnswer(
                    event_attempt_question_id=aq.id, answer="a", is_correct=i < 3
                )
            )
            db.session.add(
                QuestionInteraction(
                    kind="event",
                    attempt_name=attempt.name,
                    question_id=question.name,
                    user_id=user.id,
                    school_id=TEST_SCHOOL_ID,
                    dwell_ms=3000,
                    first_answer_ms=1000,
                    position_in_attempt=0,
                    blocks_seen=2,
                    blocks_total=3,
                    blocks_seen_idx="0,1",
                )
            )
        db.session.commit()

        rows, total = InsightsService().list_events(scope_school_id=None)
        assert total >= 1
        row = next(r for r in rows if r["name"] == "evt-1")
        assert row["attempts"] == 5
        assert row["completionPct"] == 80.0  # 4 of 5 finished
        assert row["accuracyPct"] == 60.0  # 3 of 5 correct
        assert row["rapidGuessPct"] == 100.0  # dwell 3s < 4s
        assert row["avgScore"] == 50.0
        assert row["flags"] == ["time_pressure"]

        detail = InsightsService().event_detail("evt-1", scope_school_id=None)
        assert detail["questions"][0]["questionCode"] == question.question_code
        assert detail["questions"][0]["accuracyPct"] == 60.0
        assert detail["questions"][0]["avgDwellMs"] == 3000
        assert detail["dropOffByPosition"] == {"0": 1}  # ea-4 abandoned at position 0

        # Regression: event distractor path (final_answers with kind="event").
        q_detail = InsightsService().question_detail(question.name, scope_school_id=None)
        assert q_detail["distractor"]["A"] == 5
        # Regression: answer_stats must sum booleans (3 of 5 correct -> 60%).
        assert q_detail["accuracyPct"] == 60.0


def test_insights_student_analytics(app, admin, teacher):
    _make_questions(admin)
    student = _student(app)  # TEST_SCHOOL_ID
    _student(app, email="sd@example.test", username="sduser", schoolId=TEST_SCHOOL_SD_ID)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    qid0 = questions[0]["questionId"]

    _ingest(
        student,
        attempt,
        [
            {"questionId": q["questionId"], "dwellMs": 5000, "firstAnswerMs": 1000}
            for q in questions
        ],
    )
    answers = {q["questionId"]: "a" for q in questions}
    answers[qid0] = "b"  # wrong
    _store_all(student, practice_name, answers)

    with app.app_context():
        from app.student.models import Student
        from framework.extensions import db

        user_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_ID).first().user_id
        other_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_SD_ID).first().user_id

    body = admin.get("/api/v1/insights/students").get_json()
    assert body["total"] >= 1
    row = next(r for r in body["items"] if r["userId"] == user_id)
    assert row["attempts"] >= 1
    assert row["accuracyPct"] == 90.0  # 9 of 10 correct

    # Search filter (exercises the User join).
    search = admin.get("/api/v1/insights/students", query_string={"q": "Budi"}).get_json()
    assert any(r["userId"] == user_id for r in search["items"])

    # Teacher sees own-school students only (never the other school).
    tbody = teacher.get("/api/v1/insights/students").get_json()
    assert any(r["userId"] == user_id for r in tbody["items"])
    assert all(r["schoolId"] == TEST_SCHOOL_ID for r in tbody["items"])
    assert all(r["userId"] != other_id for r in tbody["items"])
    # ...and cannot open another school's student detail (404).
    assert teacher.get(f"/api/v1/insights/students/{other_id}").status_code == 404

    detail = admin.get(f"/api/v1/insights/students/{user_id}").get_json()
    assert detail["userId"] == user_id
    assert detail["strugglingCount"] == 1
    # Worst question (0%) sorts first.
    assert detail["questions"][0]["questionId"] == qid0
    assert detail["questions"][0]["accuracyPct"] == 0.0


def test_insights_sort_options(app, admin):
    _make_questions(admin)
    student = _student(app)
    attempt = _create_practice(student)
    questions, practice_name = _sheet_questions(student)
    _ingest(
        student,
        attempt,
        [{"questionId": q["questionId"], "dwellMs": 2000} for q in questions],
    )
    _store_all(student, practice_name, {q["questionId"]: "a" for q in questions})

    for sort in ("updated", "attempts", "name"):
        body = admin.get(
            "/api/v1/insights/questions", query_string={"sort": sort}
        ).get_json()
        assert body["total"] >= 1
        assert body["items"]


def test_insights_event_student_sort_options(app, admin):
    for sort in ("attempts", "updated", "name"):
        assert (
            admin.get(
                "/api/v1/insights/events", query_string={"sort": sort}
            ).status_code
            == 200
        )
        assert (
            admin.get(
                "/api/v1/insights/students", query_string={"sort": sort}
            ).status_code
            == 200
        )
    # q + name sort (User join alongside the search filter)
    assert (
        admin.get(
            "/api/v1/insights/students", query_string={"sort": "name", "q": "a"}
        ).status_code
        == 200
    )


def test_insights_students_school_filter(app, admin, teacher):
    _student(app)
    _student(
        app, email="sd-student@example.test", username="sd-student",
        schoolId=TEST_SCHOOL_SD_ID,
    )

    with app.app_context():
        from app.student.models import Student
        from framework.extensions import db

        own_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_ID).first().user_id
        sd_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_SD_ID).first().user_id

    sd = admin.get(
        "/api/v1/insights/students", query_string={"schoolId": TEST_SCHOOL_SD_ID}
    ).get_json()
    assert any(r["userId"] == sd_id for r in sd["items"])
    assert all(r["schoolId"] == TEST_SCHOOL_SD_ID for r in sd["items"])
    assert all(r["userId"] != own_id for r in sd["items"])

    main = admin.get(
        "/api/v1/insights/students", query_string={"school_id": TEST_SCHOOL_ID}
    ).get_json()
    assert main["items"]
    assert all(r["schoolId"] == TEST_SCHOOL_ID for r in main["items"])

    unknown = admin.get(
        "/api/v1/insights/students",
        query_string={"schoolId": "00000000-0000-0000-0000-000000000000"},
    ).get_json()
    assert unknown["total"] == 0
    assert unknown["items"] == []

    teacher_body = teacher.get(
        "/api/v1/insights/students", query_string={"schoolId": TEST_SCHOOL_SD_ID}
    ).get_json()
    assert teacher_body["items"]
    assert all(r["schoolId"] == TEST_SCHOOL_ID for r in teacher_body["items"])
    assert all(r["userId"] != sd_id for r in teacher_body["items"])


def test_insights_events_teacher_school_scope(app, admin, teacher):
    from datetime import UTC, datetime, timedelta

    from app.event.models import Event, EventAttempt
    from app.student.models import Student
    from framework.extensions import db

    _student(app)
    _student(app, email="evt-sd@example.test", username="evt-sd", schoolId=TEST_SCHOOL_SD_ID)

    with app.app_context():
        own_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_ID).first().user_id
        sd_id = db.session.query(Student).filter_by(school_id=TEST_SCHOOL_SD_ID).first().user_id
        now = datetime.now(UTC)
        db.session.add(
            Event(
                name="evt-scope",
                event_name="Scope Event",
                category="cub",
                time_limit=60,
                event_deadline=now + timedelta(days=1),
            )
        )
        db.session.flush()
        db.session.add_all([
            EventAttempt(
                name="ea-own", student_id=own_id, event_id="evt-scope",
                started_at=now, finished_at=now,
            ),
            EventAttempt(
                name="ea-sd", student_id=sd_id, event_id="evt-scope",
                started_at=now, finished_at=now,
            ),
        ])
        db.session.commit()

    body = teacher.get("/api/v1/insights/events").get_json()
    row = next(r for r in body["items"] if r["name"] == "evt-scope")
    assert row["attempts"] == 1
    assert teacher.get("/api/v1/insights/events/evt-scope").status_code == 200
