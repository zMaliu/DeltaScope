from typing import List

from flask import Blueprint

from app.core.config import Settings
from app.core.database import Database
from app.core.security.tokens import TokenService
from app.modules.identity_access.router import create_blueprint as create_identity_access_blueprint
from app.modules.identity_access.service import IdentityAccessService
from app.modules.interactive_study.router import create_blueprint as create_interactive_study_blueprint
from app.modules.interactive_study.service import InteractiveStudyService
from app.modules.knowledge_commons.router import create_blueprint as create_knowledge_commons_blueprint
from app.modules.knowledge_commons.service import KnowledgeCommonsService
from app.modules.learning_archive.router import create_blueprints as create_learning_archive_blueprints
from app.modules.learning_archive.service import LearningArchiveService
from app.modules.learning_content.router import create_blueprint as create_learning_content_blueprint
from app.modules.learning_content.service import LearningContentService
from app.modules.media_upload.router import create_blueprints as create_media_upload_blueprints
from app.modules.media_upload.service import MediaUploadService
from app.modules.supermath_ai.router import create_blueprint as create_supermath_ai_blueprint
from app.modules.supermath_ai.service import SuperMathAiService
from app.modules.weekly_practice.router import create_blueprints as create_weekly_practice_blueprints
from app.modules.weekly_practice.service import WeeklyPracticeService


class Container:
    """Composition root wiring concrete adapters and module services by product module."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = Database(settings.db_config)
        self.token_service = TokenService.from_settings(settings)

        # 已实现 MVP 业务模块
        self.identity_access = IdentityAccessService(self.db, self.token_service, settings)
        self.weekly_practice = WeeklyPracticeService(self.db)
        self.learning_archive = LearningArchiveService(self.db, self.weekly_practice, self.identity_access)
        self.knowledge_commons = KnowledgeCommonsService(self.db, self.learning_archive)
        self.learning_content = LearningContentService(self.db)
        self.media_upload = MediaUploadService(settings)

        # SuperMath AI：用户/官方双通道 AI Provider 配置 + OpenAI 兼容 Chat（编排等目标待开发）
        self.supermath_ai = SuperMathAiService(self.db, settings)
        # 交互研习：接口骨架（业务逻辑尚未实现，路由调用返回 501）
        self.interactive_study = InteractiveStudyService()

    def blueprints(self) -> List[Blueprint]:
        weekly_practice_student, weekly_practice_teacher = create_weekly_practice_blueprints(
            self.weekly_practice
        )
        archive_ranking, archive_student = create_learning_archive_blueprints(self.learning_archive)
        media_upload_api, media_upload_files = create_media_upload_blueprints(self.media_upload)
        return [
            create_identity_access_blueprint(self.identity_access),
            weekly_practice_student,
            weekly_practice_teacher,
            create_knowledge_commons_blueprint(self.knowledge_commons),
            create_learning_content_blueprint(self.learning_content),
            archive_ranking,
            archive_student,
            media_upload_api,
            media_upload_files,
            create_supermath_ai_blueprint(self.supermath_ai),
            create_interactive_study_blueprint(self.interactive_study),
        ]
