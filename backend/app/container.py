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
from app.modules.supermath_ai.tools import ToolDependencies
from app.modules.weekly_practice.router import create_blueprints as create_weekly_practice_blueprints
from app.modules.weekly_practice.service import WeeklyPracticeService
from app.read_models.learning_hub import LearningHubService
from app.read_models.learning_insights import LearningInsightsService


class Container:
    """Composition root wiring concrete adapters and module services by product module."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = Database(settings.db_config)
        self.token_service = TokenService.from_settings(settings)

        # 组合根按无环依赖方向装配：基础模块 → 业务模块 → 只读聚合模型，模块间只依赖 public 协议。
        self.identity_access = IdentityAccessService(self.db, self.token_service, settings)
        self.learning_content = LearningContentService(self.db)
        self.learning_archive = LearningArchiveService(self.db, self.learning_content)
        # SuperMath AI 通过注入的只读回调访问其他模块的 public API，不直接依赖其实现或数据表。
        self.supermath_ai = SuperMathAiService(
            self.db,
            settings,
            tools=ToolDependencies(
                retrieve_mistakes=lambda user_id, keyword, limit: self.learning_archive.retrieve_mistakes(
                    user_id, 0, keyword, limit
                ),
                search_knowledge_cards=lambda query, limit: self.knowledge_commons.search_published_cards(
                    query, limit
                ),
                get_question=lambda question_id: self.weekly_practice.get_question_by_id(question_id),
            ),
        )
        self.weekly_practice = WeeklyPracticeService(
            self.db,
            ai=self.supermath_ai,
            archive=self.learning_archive,
            content=self.learning_content,
        )
        self.knowledge_commons = KnowledgeCommonsService(
            self.db,
            self.identity_access,
            self.learning_content,
            self.learning_archive,
            self.supermath_ai,
        )
        self.media_upload = MediaUploadService(settings)

        # 交互研习：三阶段引导，读取本人错题库与已发布知识卡。
        self.interactive_study = InteractiveStudyService(
            self.db,
            self.supermath_ai,
            self.learning_archive,
            self.learning_content,
            self.weekly_practice,
            self.knowledge_commons,
        )
        # 只读聚合模型：仅通过 public API 组合，不拥有业务表。
        self.learning_insights = LearningInsightsService(
            self.learning_archive, self.weekly_practice, self.identity_access
        )
        self.learning_hub = LearningHubService(
            self.supermath_ai,
            self.learning_archive,
            self.weekly_practice,
            self.interactive_study,
            self.knowledge_commons,
        )

    def blueprints(self) -> List[Blueprint]:
        weekly_practice_student, weekly_practice_teacher = create_weekly_practice_blueprints(
            self.weekly_practice
        )
        archive_ranking, archive_student = create_learning_archive_blueprints(
            self.learning_archive, self.learning_insights
        )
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
            create_supermath_ai_blueprint(self.supermath_ai, self.learning_hub),
            create_interactive_study_blueprint(self.interactive_study),
        ]
