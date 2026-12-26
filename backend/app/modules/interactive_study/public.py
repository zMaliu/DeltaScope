from typing import Any, Dict, Protocol


class InteractiveStudyPublicApi(Protocol):
    def get_overview_snapshot(self, user_id: int, limit: int = 3) -> Dict[str, Any]: ...
