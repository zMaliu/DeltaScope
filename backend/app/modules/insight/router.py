from typing import Any, Tuple

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok
from app.modules.insight.schemas import DashboardResponse, RankingRow
from app.modules.insight.service import InsightService


def create_blueprints(service: InsightService) -> Tuple[Blueprint, Blueprint]:
    common_bp = Blueprint("insight_common", __name__, url_prefix="/api/common")
    student_bp = Blueprint("insight_student", __name__, url_prefix="/api/student")

    @common_bp.get("/ranking")
    def ranking() -> Any:
        limit = max(1, min(int(request.args.get("limit", "50")), 100))
        rows = service.get_ranking(limit)
        return ok([RankingRow(**row).dict() for row in rows])

    @student_bp.get("/learning-dashboard")
    @auth_required(role="student")
    def learning_dashboard() -> Any:
        data = service.get_dashboard(g.user_id)
        return ok(DashboardResponse(**data).dict())

    return common_bp, student_bp
