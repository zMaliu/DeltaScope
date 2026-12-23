from typing import Any, Dict, List, Optional, Protocol


class SuperMathAiPublicApi(Protocol):
    """Public task orchestration boundary consumed by the three learning modules."""

    def run_task(
        self,
        user_id: int,
        *,
        scene: str,
        task_type: str,
        source_type: str = "",
        source_id: Optional[int] = None,
        system_prompt: str,
        user_prompt: str,
        expects_json: bool = True,
        evidence: Optional[List[Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
        request_excerpt: Optional[str] = None,
    ) -> Dict[str, Any]: ...

    def get_latest_task(
        self, user_id: int, scene: str, task_type: str, source_type: str, source_id: Optional[int]
    ) -> Optional[Dict[str, Any]]: ...
