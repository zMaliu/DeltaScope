import hashlib
from datetime import datetime

import pytest
from app.core.config import Settings
from app.core.security.passwords import hash_password, verify_password
from app.core.security.tokens import TokenService


def test_password_hash_is_salted_and_verifiable():
    first = hash_password("strong-password")
    second = hash_password("strong-password")
    assert first != second
    assert first.startswith("pbkdf2_sha256$600000$")
    assert verify_password("strong-password", first)
    assert not verify_password("wrong-password", first)


def test_legacy_sha256_hash_still_verifies():
    legacy = hashlib.sha256(b"legacy-pass").hexdigest()
    assert verify_password("legacy-pass", legacy)
    assert not verify_password("other", legacy)
    assert not verify_password("anything", "")
    assert not verify_password("anything", "pbkdf2_sha256$bad")


def test_token_roundtrip_tamper_and_expiry(monkeypatch):
    service = TokenService(secret="secret-a", expires_in=60)
    token = service.create_token({"user_id": 7, "role": "teacher"})
    payload = service.verify_token(token)
    assert payload is not None
    assert payload["user_id"] == 7
    assert payload["role"] == "teacher"
    assert TokenService(secret="secret-b", expires_in=60).verify_token(token) is None
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert service.verify_token(tampered) is None
    assert service.verify_token("not-a-token") is None
    with pytest.raises(ValueError):
        service.create_token({}, expires_in=0)


def test_expired_token_is_rejected(monkeypatch):
    import app.core.security.tokens as token_module

    service = TokenService(secret="secret-a", expires_in=60)
    token = service.create_token({"user_id": 1, "role": "student"})
    future = datetime(2030, 1, 1).timestamp()
    monkeypatch.setattr(token_module.time, "time", lambda: future)
    assert service.verify_token(token) is None


def test_production_settings_require_secrets_and_non_root_database():
    base = dict(
        app_env="production",
        db_password="configured-db-password",
        db_user="deltascope",
        token_secret="configured-test-secret-with-at-least-32-chars",
        admin_password="configured-admin-password",
        teacher_auth_code="configured-teacher-code",
    )
    Settings(**base).validate_production_config()
    with pytest.raises(RuntimeError, match="Missing required production settings"):
        Settings(**{**base, "token_secret": "", "db_password": ""}).validate_production_config()
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        Settings(**{**base, "token_secret": "short"}).validate_production_config()
    with pytest.raises(RuntimeError, match="dedicated database account"):
        Settings(**{**base, "db_user": "root"}).validate_production_config()
    with pytest.raises(RuntimeError, match="FLASK_DEBUG"):
        Settings(**{**base, "flask_debug": True}).validate_production_config()
    Settings(app_env="development", token_secret="short", db_user="root").validate_production_config()


def test_from_env_does_not_generate_a_random_secret_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("TOKEN_SECRET", raising=False)
    settings = Settings.from_env()
    assert settings.token_secret == ""
    with pytest.raises(RuntimeError, match="TOKEN_SECRET"):
        settings.validate_production_config()
