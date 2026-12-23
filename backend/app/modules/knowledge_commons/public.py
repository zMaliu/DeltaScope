from typing import Any, Dict, List, Protocol


class KnowledgeCommonsPublicApi(Protocol):
    def search_published_cards(self, query: str = "", limit: int = 3) -> List[Dict[str, Any]]: ...
