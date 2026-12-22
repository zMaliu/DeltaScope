from functools import wraps
from typing import Any, Callable, Optional

from flask import current_app, g, request

from app.core.errors import AuthenticationError, AuthorizationError
from app.core.security.tokens import TokenService


def auth_required(role: Optional[str] = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            auth_header = request.headers.get("Authorization", "")
            token = auth_header[7:].strip() if auth_header.startswith("Bearer ") else ""
            token_service: TokenService = current_app.extensions["token_service"]
            payload = token_service.verify_token(token) if token else None
            user_id = payload.get("user_id") if payload else None
            user_role = payload.get("role") if payload else None
            if user_id is None or user_id == "":
                raise AuthenticationError()
            try:
                user_id = int(user_id)
            except (TypeError, ValueError):
                raise AuthenticationError()
            if user_id < 0 or user_role not in {"student", "teacher", "admin"}:
                raise AuthenticationError()
            if role and user_role != role:
                raise AuthorizationError()
            g.user_id = user_id
            g.user_role = user_role
            g.auth_payload = payload or {}
            return func(*args, **kwargs)

        return wrapper

    return decorator
