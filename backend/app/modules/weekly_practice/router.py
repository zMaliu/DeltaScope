from typing import Any, Tuple

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import json_object, ok, validated_json
from app.modules.weekly_practice.schemas import (
    GradeResultResponse,
    GradeSubmitRequest,
    QuestionCreatedResponse,
    QuestionCreateRequest,
    QuestionResponse,
    SubmissionCreatedResponse,
    SubmissionResponse,
    WeeklyHintRequest,
    WeeklyHintResponse,
    WeeklyReviewResponse,
)
from app.modules.weekly_practice.service import WeeklyPracticeService


def _submission_response(data: Any) -> Any:
    if data is None:
        return None
    return SubmissionResponse(**data).dict()


def create_blueprints(service: WeeklyPracticeService) -> Tuple[Blueprint, Blueprint]:
    student_bp = Blueprint("weekly_practice_student", __name__, url_prefix="/api/weekly-practice/student")
    teacher_bp = Blueprint("weekly_practice_teacher", __name__, url_prefix="/api/weekly-practice/teacher")

    @student_bp.get("/question/current")
    @auth_required(role="student")
    def current_question() -> Any:
        question = service.get_current_question()
        return ok(QuestionResponse(**question).dict() if question else None)

    @student_bp.post("/answer/submit")
    @auth_required(role="student")
    def submit_student_answer() -> Any:
        result = service.submit_answer(g.user_id, json_object())
        return ok(SubmissionCreatedResponse(**result).dict())

    @student_bp.get("/answer/result")
    @auth_required(role="student")
    def answer_result() -> Any:
        question_id = int(request.args.get("question_id", "0"))
        if question_id <= 0:
            raise ValueError("question_id 无效")
        data = service.fetch_student_result(question_id, g.user_id)
        return ok(_submission_response(data))

    @student_bp.post("/hint")
    @auth_required(role="student")
    def request_hint() -> Any:
        data = service.request_hint(g.user_id, validated_json(WeeklyHintRequest))
        return ok(WeeklyHintResponse(**data).dict())

    @student_bp.get("/submission/<int:submission_id>/review")
    @auth_required(role="student")
    def get_submission_review(submission_id: int) -> Any:
        data = service.get_submission_review(g.user_id, submission_id)
        return ok(WeeklyReviewResponse(**data).dict())

    @student_bp.post("/submission/<int:submission_id>/review")
    @auth_required(role="student")
    def generate_submission_review(submission_id: int) -> Any:
        data = service.generate_submission_review(g.user_id, submission_id)
        return ok(WeeklyReviewResponse(**data).dict())

    @teacher_bp.post("/question/publish")
    @auth_required(role="teacher")
    def publish_question() -> Any:
        result = service.publish_weekly_question(g.user_id, validated_json(QuestionCreateRequest))
        return ok(QuestionCreatedResponse(**result).dict())

    @teacher_bp.get("/submissions/pending")
    @auth_required(role="teacher")
    def pending_submissions() -> Any:
        question = service.get_current_question()
        if not question:
            return ok([])
        rows = service.fetch_pending_submissions(question["id"])
        return ok([_submission_response(item) for item in rows])

    @teacher_bp.post("/submission/grade")
    @auth_required(role="teacher")
    def grade_submission() -> Any:
        result = service.grade_student_answer(validated_json(GradeSubmitRequest))
        return ok(GradeResultResponse(**result).dict())

    @teacher_bp.get("/submission/detail")
    @auth_required(role="teacher")
    def submission_detail() -> Any:
        submission_id = int(request.args.get("submission_id", "0"))
        if submission_id <= 0:
            raise ValueError("submission_id 无效")
        return ok(_submission_response(service.fetch_submission_detail(submission_id)))

    return student_bp, teacher_bp
