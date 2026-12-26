from typing import Any, Dict, List, Optional, Protocol


class LearningArchivePublicApi(Protocol):
    def record_activity(
        self,
        user_id: int,
        event_type: str,
        target_type: str = "",
        target_id: Optional[int] = None,
        conn: Optional[Any] = None,
    ) -> int: ...

    def get_event_counts(self, user_id: int) -> Dict[str, int]: ...

    def get_overview_snapshot(self, user_id: int) -> Dict[str, Any]: ...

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
    ) -> List[Dict[str, Any]]: ...

    def list_mistakes(
        self, user_id: int, knowledge_point_id: Optional[int] = None, limit: int = 50
    ) -> List[Dict[str, Any]]: ...

    def retrieve_mistakes(
        self, user_id: int, knowledge_point_id: int, knowledge_point: str, limit: int = 6
    ) -> List[Dict[str, Any]]: ...

    def correct_mistake(
        self,
        user_id: int,
        mistake_id: int,
        *,
        status: str,
        error_tag: Optional[str] = None,
        error_detail: Optional[str] = None,
    ) -> Dict[str, Any]: ...
