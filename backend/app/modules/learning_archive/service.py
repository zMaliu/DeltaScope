from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core.database import Database
from app.modules.identity_access.public import IdentityAccessPublicApi
from app.modules.learning_archive import repository as repo
from app.modules.weekly_practice.public import WeeklyPracticePublicApi


class LearningArchiveService:
    def __init__(
        self,
        db: Database,
        weekly_practice: WeeklyPracticePublicApi,
        identity_access: IdentityAccessPublicApi,
    ) -> None:
        self._db = db
        self._weekly_practice = weekly_practice
        self._identity_access = identity_access

    def record_activity(
        self,
        user_id: int,
        event_type: str,
        target_type: str = "",
        target_id: Optional[int] = None,
        conn: Optional[Any] = None,
    ) -> int:
        if conn is not None:
            return repo.insert_learning_event(conn, user_id, event_type, target_type, target_id)
        with self._db.transaction() as own_conn:
            return repo.insert_learning_event(own_conn, user_id, event_type, target_type, target_id)

    def _event_counts(self, user_id: int) -> Dict[str, int]:
        with self._db.connection() as conn:
            return repo.get_learning_event_counts(conn, user_id)

    def get_dashboard(self, user_id: int) -> Dict[str, Any]:
        counts = self._event_counts(user_id)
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
            {
                "label": "批改反馈",
                "value": f"{graded_count} 次反馈",
                "percent": min(100, graded_count * 25),
            },
            {
                "label": "论坛活跃",
                "value": f"{forum_posts} 次发帖",
                "percent": min(100, forum_posts * 20),
            },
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
                "week_score": raw_score if raw_score is not None else Decimal(0),
                "total_score": totals.get(user_id, Decimal(0)),
                "question_id": row.get("question_id") if row else None,
                "teacher_comment": row.get("teacher_comment") if row else None,
            }
            sort_key = (
                raw_score is None,
                -(raw_score if raw_score is not None else Decimal(0)),
                first_submit or datetime.max,
                user_id,
            )
            entries.append((sort_key, item))

        entries.sort(key=lambda entry: entry[0])
        return [item for _, item in entries[:limit]]
