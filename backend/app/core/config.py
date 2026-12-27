import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, FrozenSet

BASE_DIR = str(Path(__file__).resolve().parents[2])


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return int(value)


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    flask_host: str = "127.0.0.1"
    flask_port: int = 5051
    flask_debug: bool = False
    max_content_length: int = 5 * 1024 * 1024

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "deltascope"
    db_connect_timeout: int = 5
    db_read_timeout: int = 10
    db_write_timeout: int = 10

    admin_account: str = "admin"
    admin_password: str = ""
    admin_nickname: str = "系统管理员"
    teacher_auth_code: str = "gdutmath"

    token_secret: str = ""
    token_expires_in: int = 604800

    ai_official_base_url: str = "https://api.openai.com/v1"
    ai_official_api_key: str = ""
    ai_official_model: str = ""
    ai_request_timeout: int = 30
    ai_allow_private_base_url: bool = False
    ai_trusted_hosts: FrozenSet[str] = frozenset()
    ai_settings_secret: str = ""
    ai_agent_max_steps: int = 5
    ai_agent_soft_token_limit: int = 12000
    ai_agent_hard_token_limit: int = 20000
    ai_tool_result_max_chars: int = 3000
    ai_default_max_tokens: int = 0

    max_upload_mb: int = 5
    allowed_upload_extensions: FrozenSet[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
    uploads_dir: str = str(Path(BASE_DIR) / "uploads")

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def db_config(self) -> Dict[str, object]:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_user,
            "password": self.db_password,
            "database": self.db_name,
            "charset": "utf8mb4",
            "autocommit": False,
            "connect_timeout": self.db_connect_timeout,
            "read_timeout": self.db_read_timeout,
            "write_timeout": self.db_write_timeout,
        }

    @classmethod
    def from_env(cls) -> "Settings":
        app_env = os.getenv("APP_ENV", "development").strip().lower()
        is_production = app_env == "production"
        raw_token_secret = os.getenv("TOKEN_SECRET", "")
        if is_production:
            token_secret = raw_token_secret
        else:
            token_secret = raw_token_secret or secrets.token_urlsafe(32)
        uploads_dir = os.getenv("UPLOADS_DIR") or str(Path(BASE_DIR) / "uploads")
        extensions = frozenset(
            item.strip().lower()
            for item in os.getenv("ALLOWED_UPLOAD_EXTENSIONS", ".jpg,.jpeg,.png,.webp").split(",")
            if item.strip()
        )
        return cls(
            app_env=app_env,
            flask_host=os.getenv("FLASK_RUN_HOST", "127.0.0.1"),
            flask_port=_env_int("FLASK_RUN_PORT", 5051),
            flask_debug=_env_bool("FLASK_DEBUG", False),
            max_content_length=_env_int("MAX_CONTENT_LENGTH", 5 * 1024 * 1024),
            db_host=os.getenv("DB_HOST", "127.0.0.1"),
            db_port=_env_int("DB_PORT", 3306),
            db_user=os.getenv("DB_USER", "root"),
            db_password=os.getenv("DB_PASSWORD", ""),
            db_name=os.getenv("DB_NAME", "deltascope"),
            db_connect_timeout=_env_int("DB_CONNECT_TIMEOUT", 5),
            db_read_timeout=_env_int("DB_READ_TIMEOUT", 10),
            db_write_timeout=_env_int("DB_WRITE_TIMEOUT", 10),
            admin_account=os.getenv("ADMIN_ACCOUNT", "admin"),
            admin_password=os.getenv("ADMIN_PASSWORD", ""),
            admin_nickname=os.getenv("ADMIN_NICKNAME", "系统管理员"),
            teacher_auth_code=os.getenv("TEACHER_AUTH_CODE", "" if is_production else "gdutmath"),
            token_secret=token_secret,
            token_expires_in=_env_int("TOKEN_EXPIRES_IN", 604800),
            ai_official_base_url=os.getenv("AI_OFFICIAL_BASE_URL", "").strip() or "https://api.openai.com/v1",
            ai_official_api_key=os.getenv("AI_OFFICIAL_API_KEY", "").strip(),
            ai_official_model=os.getenv("AI_OFFICIAL_MODEL", "").strip(),
            ai_request_timeout=_env_int("AI_REQUEST_TIMEOUT", 30),
            ai_allow_private_base_url=_env_bool("AI_ALLOW_PRIVATE_BASE_URL", False),
            ai_trusted_hosts=frozenset(
                host.strip().lower() for host in os.getenv("AI_TRUSTED_HOSTS", "").split(",") if host.strip()
            ),
            ai_settings_secret=os.getenv("AI_SETTINGS_SECRET", ""),
            ai_agent_max_steps=_env_int("AI_AGENT_MAX_STEPS", 5),
            ai_agent_soft_token_limit=_env_int("AI_AGENT_SOFT_TOKEN_LIMIT", 12000),
            ai_agent_hard_token_limit=_env_int("AI_AGENT_HARD_TOKEN_LIMIT", 20000),
            ai_tool_result_max_chars=_env_int("AI_TOOL_RESULT_MAX_CHARS", 3000),
            ai_default_max_tokens=_env_int("AI_DEFAULT_MAX_TOKENS", 0),
            max_upload_mb=_env_int("MAX_UPLOAD_MB", 5),
            allowed_upload_extensions=extensions,
            uploads_dir=uploads_dir,
        )

    def validate_production_config(self) -> None:
        if not self.is_production:
            return

        required = {
            "DB_PASSWORD": self.db_password,
            "TOKEN_SECRET": self.token_secret,
            "ADMIN_PASSWORD": self.admin_password,
            "TEACHER_AUTH_CODE": self.teacher_auth_code,
        }
        missing = sorted(name for name, value in required.items() if not value)
        if missing:
            raise RuntimeError("Missing required production settings: " + ", ".join(missing))
        if len(required["TOKEN_SECRET"]) < 32:
            raise RuntimeError("TOKEN_SECRET must contain at least 32 characters in production")
        if self.flask_debug:
            raise RuntimeError("FLASK_DEBUG must be disabled in production")
        if self.db_user.strip().lower() == "root":
            raise RuntimeError("Production must use a dedicated database account, not root")
