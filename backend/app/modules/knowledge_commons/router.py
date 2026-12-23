from typing import Any

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.knowledge_commons.schemas import (
    ForumHomeResponse,
    ForumPostCreatedResponse,
    ForumPostRequest,
    ForumPostResponse,
)
from app.modules.knowledge_commons.service import KnowledgeCommonsService


def create_blueprint(service: KnowledgeCommonsService) -> Blueprint:
    bp = Blueprint("knowledge_commons", __name__, url_prefix="/api/knowledge-commons")

    @bp.get("/forum")
    @auth_required(role="student")
    def forum_home() -> Any:
        channel = request.args.get("channel", "")
        data = service.fetch_forum_home(channel)
        return ok(ForumHomeResponse(**data).dict())

    @bp.get("/forum/post/<int:post_id>")
    @auth_required(role="student")
    def forum_post_detail(post_id: int) -> Any:
        data = service.fetch_forum_post(post_id)
        return ok(ForumPostResponse(**data).dict())

    @bp.post("/forum/post")
    @auth_required(role="student")
    def forum_publish_post() -> Any:
        data = service.publish_forum_post(g.user_id, validated_json(ForumPostRequest))
        return ok(ForumPostCreatedResponse(**data).dict())

    return bp
