"""Add per-user AI provider settings owned by supermath_ai.

Revision ID: 0003_user_ai_settings
Revises: 0002_seed_content
Create Date: 2026-12-23
"""

from alembic import op

revision = "0003_user_ai_settings"
down_revision = "0002_seed_content"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE user_ai_settings (
            user_id BIGINT PRIMARY KEY,
            base_url VARCHAR(512) NOT NULL,
            api_key_encrypted TEXT NOT NULL,
            api_key_hint VARCHAR(16) NOT NULL DEFAULT '',
            model VARCHAR(128) NOT NULL,
            enabled TINYINT(1) NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_user_ai_settings_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS user_ai_settings")
