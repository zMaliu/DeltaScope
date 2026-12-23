from typing import Any

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.knowledge_commons.schemas import (
    CardUpdateRequest,
    ForumHomeResponse,
    ForumPostCreatedResponse,
    ForumPostRequest,
    ForumPostResponse,
    ForumReplyCreatedResponse,
    ForumReplyRequest,
    KnowledgeCardResponse,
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
        data = service.fetch_forum_post(post_id, g.user_id)
        return ok(ForumPostResponse(**data).dict())

    @bp.post("/forum/post")
    @auth_required(role="student")
    def forum_publish_post() -> Any:
        data = service.publish_forum_post(g.user_id, validated_json(ForumPostRequest))
        return ok(ForumPostCreatedResponse(**data).dict())

    @bp.post("/forum/post/<int:post_id>/reply")
    @auth_required(role="student")
    def forum_reply(post_id: int) -> Any:
        data = service.add_reply(g.user_id, post_id, validated_json(ForumReplyRequest))
        return ok(ForumReplyCreatedResponse(**data).dict())

    @bp.post("/forum/post/<int:post_id>/organize")
    @auth_required(role="student")
    def forum_organize(post_id: int) -> Any:
        data = service.organize_post(g.user_id, post_id)
        return ok(KnowledgeCardResponse(**data).dict())

    @bp.get("/cards")
    @auth_required(role="student")
    def knowledge_cards() -> Any:
        scope = request.args.get("scope", "public")
        data = service.list_cards(
            g.user_id,
            scope=scope,
            keyword=request.args.get("keyword", ""),
            course=request.args.get("course", ""),
        )
        return ok([KnowledgeCardResponse(**item).dict() for item in data])

    @bp.get("/cards/<int:card_id>")
    @auth_required(role="student")
    def knowledge_card_detail(card_id: int) -> Any:
        data = service.fetch_card(g.user_id, card_id)
        return ok(KnowledgeCardResponse(**data).dict())

    @bp.put("/cards/<int:card_id>")
    @auth_required(role="student")
    def knowledge_card_update(card_id: int) -> Any:
        data = service.update_card(g.user_id, card_id, validated_json(CardUpdateRequest))
        return ok(KnowledgeCardResponse(**data).dict())

    @bp.post("/cards/<int:card_id>/confirm")
    @auth_required(role="student")
    def knowledge_card_confirm(card_id: int) -> Any:
        data = service.confirm_card(g.user_id, card_id)
        return ok(KnowledgeCardResponse(**data).dict())

    @bp.post("/cards/<int:card_id>/reject")
    @auth_required(role="student")
    def knowledge_card_reject(card_id: int) -> Any:
        data = service.reject_card(g.user_id, card_id)
        return ok(KnowledgeCardResponse(**data).dict())

    return bp
