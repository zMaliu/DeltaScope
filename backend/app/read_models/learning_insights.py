from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List

from app.modules.identity_access.public import IdentityAccessPublicApi
from app.modules.learning_archive.public import LearningArchivePublicApi
from app.modules.weekly_practice.public import WeeklyPracticePublicApi


class LearningInsightsService:
    """Application read model: dashboard and ranking composed only from public module APIs."""

    def __init__(
        self,
        learning_archive: LearningArchivePublicApi,
        weekly_practice: WeeklyPracticePublicApi,
        identity_access: IdentityAccessPublicApi,
    ) -> None:
        self._learning_archive = learning_archive
        self._weekly_practice = weekly_practice
        self._identity_access = identity_access

    def get_dashboard(self, user_id: int) -> Dict[str, Any]:
        counts = self._learning_archive.get_event_counts(user_id)
        submission_stats = self._weekly_practice.get_student_submission_stats(user_id)
        submitted_count = submission_stats["submitted_count"]
        graded_count = submission_stats["graded_count"]
        forum_posts = counts.get("forum_post", 0)
        resource_views = counts.get("resource_view", 0)
        dimensions = [
            {
                "label": "每周一题",
                "value": f"{submitted_count} 次提交",
                "percent": min(100, submitted_count * 25),
            },
            {"label": "批改反馈", "value": f"{graded_count} 次反馈", "percent": min(100, graded_count * 25)},
            {"label": "论坛活跃", "value": f"{forum_posts} 次发帖", "percent": min(100, forum_posts * 20)},
            {
                "label": "资源学习",
                "value": f"{resource_views} 次浏览",
                "percent": min(100, resource_views * 15),
            },
        ]
        suggestions: List[str] = [
            "优先保持每周一题连续提交，形成稳定的学习节奏。",
            "批改后及时查看评语，把典型错误沉淀到资源库或论坛讨论。",
            "学情预测将结合每周一题、论坛和资源浏览行为持续完善。",
        ]
        return {
            "dimensions": dimensions,
            "suggestions": suggestions,
            "stats": {
                "submitted": submitted_count,
                "graded": graded_count,
                "forum_posts": forum_posts,
                "resource_views": resource_views,
            },
        }

    def get_ranking(self, limit: int = 50) -> List[Dict[str, Any]]:
        students = self._identity_access.list_student_basics()
        weekly_rows = self._weekly_practice.get_weekly_graded_summary()
        totals = self._weekly_practice.get_total_score_map()
        weekly = {int(row["student_id"]): row for row in weekly_rows}
        entries = []
        for student in students:
            user_id = int(student["user_id"])
            row = weekly.get(user_id)
            raw_score = Decimal(row["week_score"]) if row and row.get("week_score") is not None else None
            first_submit = row.get("first_submit_time") if row else None
            item = {
                "user_id": user_id,
                "nickname": student["nickname"],
                "avatar_url": student.get("avatar_url") or "",
                "week_score": raw_score if raw_score is not None else Decimal("0.00"),
                "total_score": totals.get(user_id, Decimal("0.00")),
                "question_id": (
                    int(row["question_id"]) if row and row.get("question_id") is not None else None
                ),
                "teacher_comment": row.get("teacher_comment") if row else None,
            }
            entries.append(
                (raw_score is None, raw_score is not None and first_submit is None, first_submit, item)
            )
        entries.sort(
            key=lambda entry: (
                entry[0],
                not entry[0],
                -(entry[3]["week_score"] if entry[0] is False else Decimal("0.00")),
                entry[2] if entry[2] is not None else datetime.max,
                entry[3]["user_id"],
            )
        )
        return [entry[3] for entry in entries[: max(1, min(int(limit), 100))]]
