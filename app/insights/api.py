"""Insights API — telemetry ingest + read-side analytics for staff/teacher/admin."""
from __future__ import annotations

from flask import request
from flask_login import current_user, login_required

from app.infra.roles import insights_scope, require_insights_access
from app.insights.dto import InteractionBatchIn
from app.insights.presenters import (
    EventInsightDetailOut,
    EventInsightOut,
    QuestionInsightDetailOut,
    QuestionInsightOut,
    StudentInsightDetailOut,
    StudentInsightOut,
)
from app.insights.services import InsightsService
from framework.api import (
    BlueprintFactory,
    PageIn,
    no_content,
    ok,
    paginate,
    paginated_response,
)

bp = BlueprintFactory("insights", __name__, url_prefix="/api/v1/insights")


@bp.post("/interactions")
@login_required
def ingest_interactions():
    dto = InteractionBatchIn.validate(request.get_json(silent=True) or {})
    InsightsService().record_interactions(dto, actor_id=str(current_user.get_id()))
    return no_content()


@bp.get("/questions")
@login_required
def list_question_insights():
    if denied := require_insights_access():
        return denied
    page = PageIn.validate(request.args)
    args = request.args
    rows, total = InsightsService().list_questions(
        q=(args.get("q") or "").strip() or None,
        category=args.get("category") or None,
        difficulty_level=(
            args.get("difficultyLevel") or args.get("difficulty_level") or None
        ),
        sort=args.get("sort") or "attempts",
        page=page.page,
        per_page=page.per_page,
        scope_school_id=insights_scope(),
    )
    return paginated_response(
        paginate(
            [QuestionInsightOut.from_row(row).to_dict() for row in rows],
            total,
            page.page,
            page.per_page,
        )
    )


@bp.get("/questions/<string:name>")
@login_required
def question_insight_detail(name: str):
    if denied := require_insights_access():
        return denied
    row = InsightsService().question_detail(name, scope_school_id=insights_scope())
    return ok(QuestionInsightDetailOut(**row).to_dict())


@bp.get("/events")
@login_required
def list_event_insights():
    if denied := require_insights_access():
        return denied
    page = PageIn.validate(request.args)
    args = request.args
    rows, total = InsightsService().list_events(
        q=(args.get("q") or "").strip() or None,
        category=args.get("category") or None,
        sort=args.get("sort") or "attempts",
        page=page.page,
        per_page=page.per_page,
        scope_school_id=insights_scope(),
    )
    return paginated_response(
        paginate(
            [EventInsightOut.from_row(row).to_dict() for row in rows],
            total,
            page.page,
            page.per_page,
        )
    )


@bp.get("/events/<string:name>")
@login_required
def event_insight_detail(name: str):
    if denied := require_insights_access():
        return denied
    row = InsightsService().event_detail(name, scope_school_id=insights_scope())
    return ok(EventInsightDetailOut(**row).to_dict())


@bp.get("/students")
@login_required
def list_student_insights():
    if denied := require_insights_access():
        return denied
    page = PageIn.validate(request.args)
    args = request.args
    rows, total = InsightsService().list_students(
        q=(args.get("q") or "").strip() or None,
        school_id=args.get("schoolId") or args.get("school_id") or None,
        sort=args.get("sort") or "attempts",
        page=page.page,
        per_page=page.per_page,
        scope_school_id=insights_scope(),
    )
    return paginated_response(
        paginate(
            [StudentInsightOut.from_row(row).to_dict() for row in rows],
            total,
            page.page,
            page.per_page,
        )
    )


@bp.get("/students/<string:user_id>")
@login_required
def student_insight_detail(user_id: str):
    if denied := require_insights_access():
        return denied
    row = InsightsService().student_detail(user_id, scope_school_id=insights_scope())
    return ok(StudentInsightDetailOut(**row).to_dict())


__all__ = ["bp"]
