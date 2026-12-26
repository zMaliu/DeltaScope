from typing import Any, Dict, List, Optional

from app.core.database import Database
from app.modules.learning_archive import repository as repo
from app.modules.learning_content.public import LearningContentPublicApi


class LearningArchiveService:
    """Owns learning events and the personal mistake bank only.

    Dashboard/ranking read models live in app.read_models; knowledge point vocabulary is
    resolved through LearningContentPublicApi instead of querying knowledge_nodes here.
    """

    def __init__(self, db: Database, content: Optional[LearningContentPublicApi] = None) -> None:
        self._db = db
        self._content = content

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

    def get_event_counts(self, user_id: int) -> Dict[str, int]:
        with self._db.connection() as conn:
            return repo.get_learning_event_counts(conn, user_id)

    def get_overview_snapshot(self, user_id: int) -> Dict[str, Any]:
        with self._db.connection() as conn:
            mistakes = repo.list_mistakes(conn, user_id, limit=3)
            stats = repo.get_mistake_overview_stats(conn, user_id)
        recent = [
            {
                "id": int(row["id"]),
                "title": row["title"],
                "error_tag": row["error_tag"],
                "error_detail": row.get("error_detail") or "",
                "knowledge_point": row["knowledge_point"],
                "knowledge_point_id": row.get("knowledge_point_id"),
                "occurrence_count": int(row["occurrence_count"]),
                "confidence": row.get("confidence") or "medium",
                "confirmation_status": row["confirmation_status"],
                "source_scene": row.get("source_scene") or "",
                "updated_at": row["updated_at"],
            }
            for row in mistakes
        ]
        return {"mistakes": recent, "stats": stats}

    @staticmethod
    def _confidence(value: Any) -> str:
        normalized = str(value or "medium").strip().lower()
        return normalized if normalized in {"low", "medium", "high"} else "medium"

    def _resolve_knowledge_point_ids(self, items: List[Dict[str, Any]], fallback: str) -> List[Optional[int]]:
        resolved: List[Optional[int]] = []
        for item in items:
            if not isinstance(item, dict):
                resolved.append(None)
                continue
            error_tag = " ".join(str(item.get("tag") or "").split())[:128]
            if not error_tag:
                resolved.append(None)
                continue
            kp_name = " ".join(str(item.get("knowledge_point") or fallback or "待归类").split())[:128]
            if self._content is None:
                resolved.append(None)
            else:
                resolved.append(self._content.find_knowledge_point_id(kp_name))
        return resolved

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
        valid_items = [
            item
            for item in (items or [])
            if isinstance(item, dict) and " ".join(str(item.get("tag") or "").split())[:128]
        ]
        kp_ids = self._resolve_knowledge_point_ids(valid_items, knowledge_point_fallback)
        saved_ids: List[int] = []
        with self._db.transaction() as conn:
            for item, kp_id in zip(valid_items, kp_ids):
                error_tag = " ".join(str(item.get("tag") or "").split())[:128]
                detail = " ".join(str(item.get("detail") or "").split())[:2000]
                kp_name = " ".join(
                    str(item.get("knowledge_point") or knowledge_point_fallback or "待归类").split()
                )[:128]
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
