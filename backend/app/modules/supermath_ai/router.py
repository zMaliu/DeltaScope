from typing import Any

from flask import Blueprint, g

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.supermath_ai.schemas import AiTaskCreatedResponse, AiTaskCreateRequest, AiTaskResponse
from app.modules.supermath_ai.service import SuperMathAiService


def create_blueprint(service: SuperMathAiService) -> Blueprint:
    bp = Blueprint("supermath_ai", __name__, url_prefix="/api/supermath-ai")

    @bp.post("/tasks")
    @auth_required(role="student")
    def create_task() -> Any:
        payload = validated_json(AiTaskCreateRequest)
        data = service.create_task(g.user_id, payload)
        return ok(AiTaskCreatedResponse(**data).dict())

    @bp.get("/tasks/<int:task_id>")
    @auth_required(role="student")
    def get_task(task_id: int) -> Any:
        data = service.get_task(g.user_id, task_id)
        return ok(AiTaskResponse(**data).dict())

    return bp
