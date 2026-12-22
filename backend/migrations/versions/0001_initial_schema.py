"""Initial modular-monolith schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-22

"""

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE users (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            account VARCHAR(64) UNIQUE NOT NULL,
            password_hash VARCHAR(128) NOT NULL,
            nickname VARCHAR(64) NOT NULL,
            avatar_url VARCHAR(255) NOT NULL DEFAULT '',
            role ENUM('teacher', 'student', 'admin') NOT NULL DEFAULT 'student',
            school VARCHAR(128) NOT NULL DEFAULT '',
            college VARCHAR(128) NOT NULL DEFAULT '',
            major VARCHAR(128) NOT NULL DEFAULT '',
            grade VARCHAR(32) NOT NULL DEFAULT '',
            class_name VARCHAR(64) NOT NULL DEFAULT '',
            real_name VARCHAR(64) NOT NULL DEFAULT '',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_users_role (role)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE questions (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            teacher_id BIGINT NOT NULL,
            title VARCHAR(128) NOT NULL,
            content TEXT NOT NULL,
            image_urls JSON NOT NULL,
            max_score DECIMAL(10,2) NOT NULL,
            deadline DATETIME NOT NULL,
            status ENUM('draft', 'published', 'closed') NOT NULL DEFAULT 'published',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_questions_teacher (teacher_id),
            KEY idx_questions_deadline (deadline),
            KEY idx_questions_status (status),
            CONSTRAINT fk_questions_teacher FOREIGN KEY (teacher_id) REFERENCES users (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE submissions (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            question_id BIGINT NOT NULL,
            student_id BIGINT NOT NULL,
            answer_image_urls JSON NOT NULL,
            score DECIMAL(10,2) DEFAULT NULL,
            teacher_comment VARCHAR(500) DEFAULT NULL,
            status ENUM('submitted', 'graded') NOT NULL DEFAULT 'submitted',
            submit_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            graded_at DATETIME DEFAULT NULL,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uk_submissions_question_student (question_id, student_id),
            KEY idx_submissions_question_status (question_id, status),
            KEY idx_submissions_student (student_id),
            CONSTRAINT fk_submissions_question FOREIGN KEY (question_id) REFERENCES questions (id),
            CONSTRAINT fk_submissions_student FOREIGN KEY (student_id) REFERENCES users (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE student_scores (
            user_id BIGINT PRIMARY KEY,
            total_score DECIMAL(10,2) NOT NULL DEFAULT 0.00,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_student_scores_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE learning_resources (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            category VARCHAR(32) NOT NULL DEFAULT 'course',
            course VARCHAR(64) NOT NULL DEFAULT '',
            title VARCHAR(128) NOT NULL,
            summary VARCHAR(500) NOT NULL DEFAULT '',
            content TEXT NULL,
            status ENUM('draft', 'published', 'planning') NOT NULL DEFAULT 'planning',
            sort_order INT NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_learning_resources_category (category),
            KEY idx_learning_resources_status (status),
            KEY idx_learning_resources_sort (sort_order)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE forum_posts (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            author_id BIGINT NULL DEFAULT NULL,
            channel VARCHAR(32) NOT NULL DEFAULT 'qa',
            course VARCHAR(64) NOT NULL DEFAULT '',
            title VARCHAR(128) NOT NULL,
            content TEXT NOT NULL,
            status ENUM('draft', 'published', 'archived') NOT NULL DEFAULT 'published',
            reply_count INT NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_forum_posts_author (author_id),
            KEY idx_forum_posts_channel (channel),
            KEY idx_forum_posts_status (status),
            KEY idx_forum_posts_created (created_at),
            CONSTRAINT fk_forum_posts_author FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE knowledge_nodes (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            parent_id BIGINT DEFAULT NULL,
            course VARCHAR(64) NOT NULL DEFAULT '',
            name VARCHAR(64) NOT NULL,
            description VARCHAR(500) NOT NULL DEFAULT '',
            difficulty INT NOT NULL DEFAULT 1,
            sort_order INT NOT NULL DEFAULT 0,
            status ENUM('planning', 'available') NOT NULL DEFAULT 'planning',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_knowledge_nodes_parent (parent_id),
            KEY idx_knowledge_nodes_course (course),
            KEY idx_knowledge_nodes_sort (sort_order),
            CONSTRAINT fk_knowledge_nodes_parent FOREIGN KEY (parent_id) REFERENCES knowledge_nodes (id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )
    op.execute(
        """
        CREATE TABLE learning_events (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            user_id BIGINT NOT NULL,
            event_type VARCHAR(32) NOT NULL,
            target_type VARCHAR(32) NOT NULL DEFAULT '',
            target_id BIGINT DEFAULT NULL,
            metadata JSON NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_learning_events_user (user_id),
            KEY idx_learning_events_type (event_type),
            KEY idx_learning_events_created (created_at),
            CONSTRAINT fk_learning_events_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS learning_events")
    op.execute("DROP TABLE IF EXISTS forum_posts")
    op.execute("DROP TABLE IF EXISTS knowledge_nodes")
    op.execute("DROP TABLE IF EXISTS student_scores")
    op.execute("DROP TABLE IF EXISTS submissions")
    op.execute("DROP TABLE IF EXISTS questions")
    op.execute("DROP TABLE IF EXISTS learning_resources")
    op.execute("DROP TABLE IF EXISTS users")
