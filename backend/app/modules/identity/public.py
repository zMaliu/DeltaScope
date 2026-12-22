from typing import Any, Dict, List, Protocol


class IdentityPublicApi(Protocol):
    def list_student_basics(self) -> List[Dict[str, Any]]: ...
