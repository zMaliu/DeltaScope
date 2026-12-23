"""SuperMath AI learning loop: task audit, mistake bank, study sessions, replies and knowledge cards.

Revision ID: 0004_supermath_learning_loop
Revises: 0003_user_ai_settings
Create Date: 2026-12-23
"""

from alembic import op

revision = "0004_supermath_learning_loop"
down_revision = "0003_user_ai_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE submissions ADD COLUMN answer_text MEDIUMTEXT NULL AFTER answer_image_urls")
    op.execute(
        """
        CREATE TABLE ai_tasks (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            user_id BIGINT NOT NULL,
            scene VARCHAR(32) NOT NULL,
            task_type VARCHAR(32) NOT NULL,
            source_type VARCHAR(32) NOT NULL DEFAULT '',
            source_id BIGINT NULL,
            provider_source VARCHAR(16) NOT NULL DEFAULT '',
            model VARCHAR(128) NOT NULL DEFAULT '',
            prompt_version VARCHAR(32) NOT NULL DEFAULT 'v1',
            status VARCHAR(16) NOT NULL DEFAULT 'succeeded',
            verification_status VARCHAR(32) NOT NULL DEFAULT 'AI_GENERATED',
            request_excerpt TEXT NULL,
            output_text LONGTEXT NULL,
            output_json JSON NULL,
            evidence JSON NULL,
            error_message VARCHAR(255) NOT NULL DEFAULT '',
            latency_ms INT NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_ai_tasks_user (user_id, created_at),
            KEY idx_ai_tasks_source (scene, task_type, source_type, source_id),
            CONSTRAINT fk_ai_tasks_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE learning_mistakes (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            user_id BIGINT NOT NULL,
            knowledge_point_id BIGINT NULL,
            knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
            source_scene VARCHAR(32) NOT NULL,
            source_type VARCHAR(32) NOT NULL DEFAULT '',
            source_id BIGINT NULL,
            ai_task_id BIGINT NULL,
            title VARCHAR(255) NOT NULL,
            question_snapshot TEXT NULL,
            student_step TEXT NULL,
            error_tag VARCHAR(128) NOT NULL,
            error_detail TEXT NULL,
            confidence VARCHAR(16) NOT NULL DEFAULT 'medium',
            confirmation_status VARCHAR(24) NOT NULL DEFAULT 'pending',
            verification_status VARCHAR(32) NOT NULL DEFAULT 'AI_GENERATED',
            occurrence_count INT NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            last_seen_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_mistakes_user (user_id, updated_at),
            KEY idx_mistakes_kp (user_id, knowledge_point_id),
            KEY idx_mistakes_tag (user_id, error_tag),
            CONSTRAINT fk_mistakes_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT fk_mistakes_kp FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_nodes (id) ON DELETE SET NULL,
            CONSTRAINT fk_mistakes_task FOREIGN KEY (ai_task_id) REFERENCES ai_tasks (id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE study_sessions (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            user_id BIGINT NOT NULL,
            knowledge_point_id BIGINT NOT NULL,
            question_id BIGINT NULL,
            topic VARCHAR(128) NOT NULL,
            course VARCHAR(64) NOT NULL DEFAULT '',
            phase ENUM('understand', 'solve', 'verify') NOT NULL DEFAULT 'understand',
            status ENUM('active', 'completed', 'aborted') NOT NULL DEFAULT 'active',
            summary TEXT NULL,
            recommendation_json JSON NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            finished_at DATETIME NULL,
            KEY idx_study_sessions_user (user_id, updated_at),
            CONSTRAINT fk_study_sessions_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT fk_study_sessions_kp FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_nodes (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE study_steps (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            session_id BIGINT NOT NULL,
            user_id BIGINT NOT NULL,
            role ENUM('student', 'ai') NOT NULL,
            kind VARCHAR(24) NOT NULL DEFAULT 'message',
            content MEDIUMTEXT NOT NULL,
            image_urls JSON NULL,
            hint_level INT NOT NULL DEFAULT 0,
            verdict VARCHAR(24) NOT NULL DEFAULT '',
            next_action VARCHAR(24) NOT NULL DEFAULT 'continue',
            verification_status VARCHAR(32) NOT NULL DEFAULT 'AI_GENERATED',
            meta JSON NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_study_steps_session (session_id, id),
            CONSTRAINT fk_study_steps_session FOREIGN KEY (session_id) REFERENCES study_sessions (id) ON DELETE CASCADE,
            CONSTRAINT fk_study_steps_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE forum_replies (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            post_id BIGINT NOT NULL,
            author_id BIGINT NOT NULL,
            content TEXT NOT NULL,
            status VARCHAR(16) NOT NULL DEFAULT 'published',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_forum_replies_post (post_id, created_at),
            CONSTRAINT fk_forum_replies_post FOREIGN KEY (post_id) REFERENCES forum_posts (id) ON DELETE CASCADE,
            CONSTRAINT fk_forum_replies_author FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE knowledge_cards (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            author_id BIGINT NOT NULL,
            source_post_id BIGINT NULL,
            source_post_version INT NOT NULL DEFAULT 1,
            title VARCHAR(128) NOT NULL,
            summary VARCHAR(500) NOT NULL DEFAULT '',
            content MEDIUMTEXT NOT NULL,
            course VARCHAR(64) NOT NULL DEFAULT '',
            knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
            tags JSON NULL,
            related_post_ids JSON NULL,
            source_refs JSON NULL,
            status ENUM('draft', 'published', 'rejected') NOT NULL DEFAULT 'draft',
            version INT NOT NULL DEFAULT 1,
            ai_task_id BIGINT NULL,
            verification_status VARCHAR(32) NOT NULL DEFAULT 'AI_GENERATED',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            confirmed_at DATETIME NULL,
            UNIQUE KEY uk_knowledge_cards_source (source_post_id),
            KEY idx_knowledge_cards_status (status, updated_at),
            KEY idx_knowledge_cards_author (author_id),
            CONSTRAINT fk_knowledge_cards_author FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT fk_knowledge_cards_post FOREIGN KEY (source_post_id) REFERENCES forum_posts (id) ON DELETE SET NULL,
            CONSTRAINT fk_knowledge_cards_task FOREIGN KEY (ai_task_id) REFERENCES ai_tasks (id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE knowledge_card_revisions (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            card_id BIGINT NOT NULL,
            version INT NOT NULL,
            title VARCHAR(128) NOT NULL,
            summary VARCHAR(500) NOT NULL DEFAULT '',
            content MEDIUMTEXT NOT NULL,
            course VARCHAR(64) NOT NULL DEFAULT '',
            knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
            tags JSON NULL,
            change_type VARCHAR(24) NOT NULL,
            changed_by BIGINT NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_card_revisions_card (card_id, version),
            CONSTRAINT fk_card_revisions_card FOREIGN KEY (card_id) REFERENCES knowledge_cards (id) ON DELETE CASCADE,
            CONSTRAINT fk_card_revisions_user FOREIGN KEY (changed_by) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS knowledge_card_revisions")
    op.execute("DROP TABLE IF EXISTS knowledge_cards")
    op.execute("DROP TABLE IF EXISTS forum_replies")
    op.execute("DROP TABLE IF EXISTS study_steps")
    op.execute("DROP TABLE IF EXISTS study_sessions")
    op.execute("DROP TABLE IF EXISTS learning_mistakes")
    op.execute("DROP TABLE IF EXISTS ai_tasks")
    op.execute("ALTER TABLE submissions DROP COLUMN answer_text")
