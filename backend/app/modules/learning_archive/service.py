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

    @staticmethod
    def _confidence(value: Any) -> str:
        normalized = str(value or "medium").strip().lower()
        return normalized if normalized in {"low", "medium", "high"} else "medium"

    def save_mistakes(
        self,
        user_id: int,
        *,
        source_scene: str,
        source_type: str,
        source_id: Optional[int],
        ai_task_id: Optional[int],
        title: str,
        knowledge_point_fallback: str = "",
        question_snapshot: Optional[str] = None,
        student_step: Optional[str] = None,
        items: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        saved_ids: List[int] = []
        with self._db.transaction() as conn:
            for item in items or []:
                if not isinstance(item, dict):
                    continue
                error_tag = " ".join(str(item.get("tag") or "").split())[:128]
                if not error_tag:
                    continue
                detail = " ".join(str(item.get("detail") or "").split())[:2000]
                kp_name = " ".join(
                    str(item.get("knowledge_point") or knowledge_point_fallback or "待归类").split()
                )[:128]
                kp_id = repo.find_knowledge_point_by_name(conn, kp_name)
                confidence = self._confidence(item.get("confidence"))
                existing = repo.find_existing_mistake(conn, user_id, error_tag, kp_id, kp_name)
                if existing:
                    repo.update_mistake_occurrence(
                        conn,
                        int(existing["id"]),
                        error_detail=detail,
                        confidence=confidence,
                        knowledge_point_id=kp_id,
                        student_step=(str(student_step)[:5000] if student_step else None),
                    )
                    saved_ids.append(int(existing["id"]))
                    continue
                mistake_id = repo.insert_mistake(
                    conn,
                    user_id,
                    source_scene=source_scene,
                    source_type=source_type,
                    source_id=source_id,
                    ai_task_id=ai_task_id,
                    knowledge_point_id=kp_id,
                    knowledge_point=kp_name,
                    title=(str(title or "学习错题")[:255]),
                    question_snapshot=(str(question_snapshot)[:5000] if question_snapshot else None),
                    student_step=(str(student_step)[:5000] if student_step else None),
                    error_tag=error_tag,
                    error_detail=detail,
                    confidence=confidence,
                )
                saved_ids.append(mistake_id)
            saved: List[Dict[str, Any]] = []
            for mistake_id in saved_ids:
                row = repo.get_mistake(conn, mistake_id)
                if row:
                    saved.append(row)
        return saved

    def list_mistakes(
        self, user_id: int, knowledge_point_id: Optional[int] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._db.connection() as conn:
            return repo.list_mistakes(conn, user_id, knowledge_point_id, safe_limit)

    def retrieve_mistakes(
        self, user_id: int, knowledge_point_id: int, knowledge_point: str, limit: int = 6
    ) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 20))
        with self._db.connection() as conn:
            return repo.retrieve_mistakes(conn, user_id, knowledge_point_id, knowledge_point, safe_limit)

    def correct_mistake(
        self,
        user_id: int,
        mistake_id: int,
        *,
        status: str,
        error_tag: Optional[str] = None,
        error_detail: Optional[str] = None,
    ) -> Dict[str, Any]:
        allowed = {"confirmed", "corrected", "pending"}
        if status not in allowed:
            raise ValueError("错题确认状态不合法")
        tag = None
        if error_tag is not None:
            tag = " ".join(error_tag.split())[:128]
            if not tag:
                raise ValueError("错因标签不能为空")
        detail = None
        if error_detail is not None:
            detail = " ".join(error_detail.split())[:2000]
        with self._db.transaction() as conn:
            existing = repo.get_mistake(conn, mistake_id)
            if not existing or int(existing["user_id"]) != int(user_id):
                raise ValueError("错题记录不存在")
            repo.update_mistake_confirmation(conn, mistake_id, status, tag, detail)
            updated = repo.get_mistake(conn, mistake_id)
        if not updated:
            raise ValueError("错题记录不存在")
        return updated

    def list_knowledge_points(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.list_knowledge_points(conn)
