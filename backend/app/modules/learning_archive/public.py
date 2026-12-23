from typing import Any, Optional, Protocol


class LearningArchivePublicApi(Protocol):
    def record_activity(
        self,
        user_id: int,
        event_type: str,
        target_type: str = "",
        target_id: Optional[int] = None,
        conn: Optional[Any] = None,
    ) -> int: ...
