from typing import List

from flask import Blueprint

from app.core.config import Settings
from app.core.database import Database
from app.core.security.tokens import TokenService
from app.modules.assessment.router import create_blueprints as create_assessment_blueprints
from app.modules.assessment.service import AssessmentService
from app.modules.community.router import create_blueprint as create_community_blueprint
from app.modules.community.service import CommunityService
from app.modules.identity.router import create_blueprint as create_identity_blueprint
from app.modules.identity.service import IdentityService
from app.modules.insight.router import create_blueprints as create_insight_blueprints
from app.modules.insight.service import InsightService
from app.modules.learning.router import create_blueprint as create_learning_blueprint
from app.modules.learning.service import LearningService
from app.modules.media.router import create_blueprints as create_media_blueprints
from app.modules.media.service import MediaService


class Container:
    """Composition root wiring concrete adapters and module services."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = Database(settings.db_config)
        self.token_service = TokenService.from_settings(settings)
        self.identity = IdentityService(self.db, self.token_service, settings)
        self.assessment = AssessmentService(self.db)
        self.insight = InsightService(self.db, self.assessment, self.identity)
        self.community = CommunityService(self.db, self.insight)
        self.learning = LearningService(self.db)
        self.media = MediaService(settings)

    def blueprints(self) -> List[Blueprint]:
        assessment_student, assessment_teacher = create_assessment_blueprints(self.assessment)
        insight_common, insight_student = create_insight_blueprints(self.insight)
        media_api, media_files = create_media_blueprints(self.media)
        return [
            create_identity_blueprint(self.identity),
            assessment_student,
            assessment_teacher,
            create_community_blueprint(self.community),
            create_learning_blueprint(self.learning),
            insight_common,
            insight_student,
            media_api,
            media_files,
        ]
