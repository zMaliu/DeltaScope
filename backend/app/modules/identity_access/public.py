from typing import Any, Dict, List, Protocol


class IdentityAccessPublicApi(Protocol):
    def list_student_basics(self) -> List[Dict[str, Any]]: ...
