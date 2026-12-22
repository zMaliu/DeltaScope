from typing import Dict

import pytest
from app import create_app
from app.container import Container
from app.core.config import Settings
from app.core.security.tokens import TokenService


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        app_env="development",
        token_secret="unit-test-token-secret",
        token_expires_in=3600,
        admin_account="admin",
        admin_password="admin12345",
        teacher_auth_code="gdutmath",
        uploads_dir=str(tmp_path / "uploads"),
    )


@pytest.fixture
def container(settings: Settings) -> Container:
    return Container(settings)


@pytest.fixture
def app(settings: Settings, container: Container):
    return create_app(settings, container)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def token_service(settings: Settings) -> TokenService:
    return TokenService.from_settings(settings)


def auth_headers(token_service: TokenService, user_id: int = 1, role: str = "student") -> Dict[str, str]:
    token = token_service.create_token({"user_id": user_id, "role": role})
    return {"Authorization": "Bearer " + token}
