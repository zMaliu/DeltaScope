from typing import Any, Dict, List, Protocol


class KnowledgeCommonsPublicApi(Protocol):
    def search_published_cards(self, query: str = "", limit: int = 3) -> List[Dict[str, Any]]: ...

    def get_public_cards_overview(self, limit: int = 3) -> Dict[str, Any]: ...
