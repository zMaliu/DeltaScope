from typing import Any, Dict, Optional, Protocol


class LearningContentPublicApi(Protocol):
    def get_knowledge_node(self, knowledge_point_id: int) -> Optional[Dict[str, Any]]: ...
