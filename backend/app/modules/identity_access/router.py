from typing import Any, List

from flask import Blueprint, g, request

from app.core.auth import auth_required
from app.core.http import ok, validated_json
from app.modules.identity_access.schemas import (
    AccountRequest,
    AdminRoleResult,
    AuthResult,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    SelectRoleRequest,
    UserSummary,
)
from app.modules.identity_access.service import IdentityAccessService


def create_blueprint(service: IdentityAccessService) -> Blueprint:
    bp = Blueprint("identity_access", __name__, url_prefix="/api/identity-access")

    @bp.post("/auth/register")
    def register() -> Any:
        data = service.register_user(validated_json(RegisterRequest))
        return ok(AuthResult(**data).dict())

    @bp.post("/auth/login")
    def login() -> Any:
        data = service.login_user(validated_json(LoginRequest))
        return ok(AuthResult(**data).dict())

    @bp.post("/auth/select-role")
    @auth_required()
    def auth_select_role() -> Any:
        payload = validated_json(SelectRoleRequest)
        data = service.select_role(
            g.user_id, payload.get("target_role", ""), payload.get("teacher_auth_code", "")
        )
        return ok(AuthResult(**data).dict())

    @bp.get("/admin/users/search")
    @auth_required(role="admin")
    def admin_search_users() -> Any:
        keyword = request.args.get("keyword", "")
        rows: List[UserSummary] = [UserSummary(**item) for item in service.search_users(keyword)]
        return ok([item.dict() for item in rows])

    @bp.post("/admin/role/teacher/grant")
    @auth_required(role="admin")
    def admin_grant_teacher() -> Any:
        payload = validated_json(AccountRequest)
        data = service.grant_teacher_role(payload.get("account", ""))
        return ok(AdminRoleResult(**data).dict())

    @bp.post("/admin/role/teacher/revoke")
    @auth_required(role="admin")
    def admin_revoke_teacher() -> Any:
        payload = validated_json(AccountRequest)
        data = service.revoke_teacher_role(payload.get("account", ""))
        return ok(AdminRoleResult(**data).dict())

    @bp.get("/profile/me")
    @auth_required()
    def my_profile() -> Any:
        data = service.get_my_profile(g.user_id)
        return ok(ProfileResponse(**data).dict())

    @bp.post("/profile/update")
    @auth_required()
    def update_profile() -> Any:
        data = service.update_my_profile(g.user_id, g.user_role, validated_json(ProfileUpdateRequest))
        return ok(ProfileResponse(**data).dict())

    return bp
