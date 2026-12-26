from typing import Any, Tuple

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.learning_archive.schemas import (
    DashboardResponse,
    MistakeCorrectionRequest,
    MistakeResponse,
    RankingRow,
)
from app.modules.learning_archive.service import LearningArchiveService
from app.read_models.learning_insights import LearningInsightsService


def create_blueprints(
    service: LearningArchiveService, insights: LearningInsightsService
) -> Tuple[Blueprint, Blueprint]:
    ranking_bp = Blueprint("learning_archive_ranking", __name__, url_prefix="/api/learning-archive")
    student_bp = Blueprint("learning_archive_student", __name__, url_prefix="/api/learning-archive")

    @ranking_bp.get("/ranking")
    def ranking() -> Any:
        limit = max(1, min(int(request.args.get("limit", "50")), 100))
        rows = insights.get_ranking(limit)
        return ok([RankingRow(**row).dict() for row in rows])

    @student_bp.get("/dashboard")
    @auth_required(role="student")
    def learning_dashboard() -> Any:
        data = insights.get_dashboard(g.user_id)
        return ok(DashboardResponse(**data).dict())

    @student_bp.get("/mistakes")
    @auth_required(role="student")
    def list_mistakes() -> Any:
        limit = max(1, min(int(request.args.get("limit", "50")), 100))
        data = service.list_mistakes(g.user_id, limit=limit)
        return ok([MistakeResponse(**item).dict() for item in data])

    @student_bp.post("/mistakes/<int:mistake_id>/correct")
    @auth_required(role="student")
    def correct_mistake(mistake_id: int) -> Any:
        payload = validated_json(MistakeCorrectionRequest)
        data = service.correct_mistake(g.user_id, mistake_id, **payload)
        return ok(MistakeResponse(**data).dict())

    return ranking_bp, student_bp
