from typing import Any

from flask import Blueprint, request

from app.core.auth import auth_required
from app.core.http import ok
from app.modules.learning.schemas import (
    KnowledgeGraphResponse,
    ResourceCenterResponse,
    ResourceDetailResponse,
)
from app.modules.learning.service import LearningService


def create_blueprint(service: LearningService) -> Blueprint:
    bp = Blueprint("learning", __name__, url_prefix="/api/student")

    @bp.get("/resources")
    @auth_required(role="student")
    def resource_center() -> Any:
        category = request.args.get("category", "")
        return ok(ResourceCenterResponse(**service.fetch_resource_center(category)).dict())

    @bp.get("/resources/<int:resource_id>")
    @auth_required(role="student")
    def resource_detail(resource_id: int) -> Any:
        return ok(ResourceDetailResponse(**service.fetch_resource_detail(resource_id)).dict())

    @bp.get("/knowledge-graph")
    @auth_required(role="student")
    def knowledge_graph() -> Any:
        course = request.args.get("course", "")
        return ok(KnowledgeGraphResponse(**service.fetch_knowledge_graph(course)).dict())

    return bp
