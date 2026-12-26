from typing import Any, Dict, List, Protocol


class IdentityAccessPublicApi(Protocol):
    def list_student_basics(self) -> List[Dict[str, Any]]: ...

    def get_users_basics(self, user_ids: List[int]) -> Dict[int, Dict[str, Any]]: ...
