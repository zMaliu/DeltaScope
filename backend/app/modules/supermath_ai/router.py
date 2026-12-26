from typing import Any

from flask import Blueprint, g

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.supermath_ai.schemas import (
    AiChatRequest,
    AiChatResponse,
    AiOverviewResponse,
    AiProviderStatusResponse,
    AiProviderTestResponse,
    AiProviderUpdateRequest,
)
from app.modules.supermath_ai.service import SuperMathAiService
from app.read_models.learning_hub import LearningHubService


def create_blueprint(service: SuperMathAiService, hub: LearningHubService) -> Blueprint:
    bp = Blueprint("supermath_ai", __name__, url_prefix="/api/supermath-ai")

    @bp.get("/provider")
    @auth_required()
    def get_provider() -> Any:
        data = service.get_provider_status(g.user_id)
        return ok(AiProviderStatusResponse(**data).dict())

    @bp.put("/provider")
    @auth_required()
    def save_provider() -> Any:
        payload = validated_json(AiProviderUpdateRequest)
        data = service.save_user_provider(g.user_id, payload)
        return ok(AiProviderStatusResponse(**data).dict())

    @bp.delete("/provider")
    @auth_required()
    def delete_provider() -> Any:
        data = service.delete_user_provider(g.user_id)
        return ok(AiProviderStatusResponse(**data).dict())

    @bp.post("/provider/test")
    @auth_required()
    def test_provider() -> Any:
        data = service.test_provider(g.user_id)
        return ok(AiProviderTestResponse(**data).dict())

    @bp.post("/chat")
    @auth_required()
    def chat() -> Any:
        payload = validated_json(AiChatRequest)
        data = service.chat(g.user_id, payload)
        return ok(AiChatResponse(**data).dict())

    @bp.get("/overview")
    @auth_required()
    def overview() -> Any:
        return ok(AiOverviewResponse(**hub.overview(g.user_id)).dict())

    return bp
