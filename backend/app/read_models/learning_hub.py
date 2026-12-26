from typing import Any, Dict

from app.modules.interactive_study.public import InteractiveStudyPublicApi
from app.modules.knowledge_commons.public import KnowledgeCommonsPublicApi
from app.modules.learning_archive.public import LearningArchivePublicApi
from app.modules.supermath_ai.public import SuperMathAiPublicApi
from app.modules.weekly_practice.public import WeeklyPracticePublicApi


class LearningHubService:
    """Read model for the SuperMath AI overview, composed exclusively from public module APIs."""

    def __init__(
        self,
        ai: SuperMathAiPublicApi,
        archive: LearningArchivePublicApi,
        weekly_practice: WeeklyPracticePublicApi,
        interactive_study: InteractiveStudyPublicApi,
        knowledge_commons: KnowledgeCommonsPublicApi,
    ) -> None:
        self._ai = ai
        self._archive = archive
        self._weekly = weekly_practice
        self._interactive = interactive_study
        self._knowledge = knowledge_commons

    def overview(self, user_id: int) -> Dict[str, Any]:
        provider = self._ai.get_provider_status(user_id)
        archive_snapshot = self._archive.get_overview_snapshot(user_id)
        sessions_snapshot = self._interactive.get_overview_snapshot(user_id, limit=3)
        cards_snapshot = self._knowledge.get_public_cards_overview(limit=3)
        weekly_snapshot = self._weekly.get_weekly_snapshot(user_id)
        stats = {
            "mistakes_total": int(archive_snapshot["stats"].get("total", 0)),
            "mistakes_pending": int(archive_snapshot["stats"].get("pending", 0)),
            "repeated_mistakes": int(archive_snapshot["stats"].get("repeated", 0)),
            "sessions_completed": int(sessions_snapshot["stats"].get("completed", 0)),
            "cards_published": int(cards_snapshot.get("total", 0)),
        }
        return {
            "provider": {
                "effective_source": provider["effective_source"],
                "official_available": provider["official_available"],
                "official_model": provider["official_model"],
                "model": provider["model"],
                "user_configured": provider["user_configured"],
                "policy": provider["policy"],
            },
            "mistakes": archive_snapshot["mistakes"],
            "sessions": sessions_snapshot["sessions"],
            "cards": cards_snapshot["cards"],
            "weekly": weekly_snapshot,
            "stats": stats,
        }
