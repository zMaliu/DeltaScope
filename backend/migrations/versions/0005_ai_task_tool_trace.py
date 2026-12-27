"""ai_tasks tool trace

Revision ID: 0005_ai_task_tool_trace
Revises: 0004_supermath_learning_loop
Create Date: 2026-12-26
"""

from alembic import op

revision = "0005_ai_task_tool_trace"
down_revision = "0004_supermath_learning_loop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE ai_tasks ADD COLUMN tool_trace JSON NULL AFTER latency_ms")


def downgrade() -> None:
    op.execute("ALTER TABLE ai_tasks DROP COLUMN tool_trace")
