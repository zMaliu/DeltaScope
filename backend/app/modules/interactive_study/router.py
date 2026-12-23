from typing import Any

from flask import Blueprint, g

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.interactive_study.schemas import (
    StudySessionCreatedResponse,
    StudySessionCreateRequest,
    StudySessionFinishedResponse,
    StudySessionFinishRequest,
    StudySessionResponse,
    StudyStepRequest,
    StudyStepResponse,
)
from app.modules.interactive_study.service import InteractiveStudyService


def create_blueprint(service: InteractiveStudyService) -> Blueprint:
    bp = Blueprint("interactive_study", __name__, url_prefix="/api/interactive-study")

    @bp.post("/sessions")
    @auth_required(role="student")
    def create_session() -> Any:
        data = service.create_session(g.user_id, validated_json(StudySessionCreateRequest))
        return ok(StudySessionCreatedResponse(**data).dict())

    @bp.get("/sessions")
    @auth_required(role="student")
    def list_sessions() -> Any:
        return ok(service.list_sessions(g.user_id))

    @bp.get("/sessions/<int:session_id>")
    @auth_required(role="student")
    def get_session(session_id: int) -> Any:
        data = service.get_session(g.user_id, session_id)
        return ok(StudySessionResponse(**data).dict())

    @bp.post("/sessions/<int:session_id>/opening/retry")
    @auth_required(role="student")
    def retry_opening(session_id: int) -> Any:
        data = service.retry_opening(g.user_id, session_id)
        return ok(StudySessionCreatedResponse(**data).dict())

    @bp.post("/sessions/<int:session_id>/steps")
    @auth_required(role="student")
    def submit_step(session_id: int) -> Any:
        data = service.submit_step(g.user_id, session_id, validated_json(StudyStepRequest))
        return ok(StudyStepResponse(**data).dict())

    @bp.post("/sessions/<int:session_id>/finish")
    @auth_required(role="student")
    def finish_session(session_id: int) -> Any:
        data = service.finish_session(g.user_id, session_id, validated_json(StudySessionFinishRequest))
        return ok(StudySessionFinishedResponse(**data).dict())

    return bp
