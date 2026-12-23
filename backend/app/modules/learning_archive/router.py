from typing import Any, Tuple

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok
from app.modules.learning_archive.schemas import DashboardResponse, RankingRow
from app.modules.learning_archive.service import LearningArchiveService


def create_blueprints(service: LearningArchiveService) -> Tuple[Blueprint, Blueprint]:
    ranking_bp = Blueprint("learning_archive_ranking", __name__, url_prefix="/api/learning-archive")
    student_bp = Blueprint("learning_archive_student", __name__, url_prefix="/api/learning-archive")

    @ranking_bp.get("/ranking")
    def ranking() -> Any:
        limit = max(1, min(int(request.args.get("limit", "50")), 100))
        rows = service.get_ranking(limit)
        return ok([RankingRow(**row).dict() for row in rows])

    @student_bp.get("/dashboard")
    @auth_required(role="student")
    def learning_dashboard() -> Any:
        data = service.get_dashboard(g.user_id)
        return ok(DashboardResponse(**data).dict())

    return ranking_bp, student_bp
