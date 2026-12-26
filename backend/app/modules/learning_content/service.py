from typing import Any, Dict, List, Optional

from app.core.database import Database
from app.modules.learning_content import repository as repo


class LearningContentService:
    def __init__(self, db: Database) -> None:
        self._db = db

    def fetch_resource_center(self, category: str = "") -> Dict[str, Any]:
        with self._db.connection() as conn:
            resources: List[Dict[str, Any]] = repo.list_resources(conn, category=category, limit=30)
        filters = [
            {"label": "全部", "value": ""},
            {"label": "课程资料", "value": "course"},
            {"label": "题目解析", "value": "solution"},
            {"label": "备考专题", "value": "exam"},
        ]
        return {"filters": filters, "resources": resources}

    def fetch_resource_detail(self, resource_id: int) -> Dict[str, Any]:
        with self._db.connection() as conn:
            resource = repo.get_resource(conn, resource_id)
        if not resource:
            raise ValueError("资源不存在或暂不可查看")
        return resource

    def fetch_knowledge_graph(self, course: str = "") -> Dict[str, Any]:
        with self._db.connection() as conn:
            nodes: List[Dict[str, Any]] = repo.list_knowledge_nodes(conn, course=course)
        rules = [
            "每个知识点对应一个星球节点。",
            "完成测试或每周一题后点亮节点。",
            "后续由学情数据推荐下一站。",
        ]
        return {"nodes": nodes, "rules": rules}

    def get_knowledge_node(self, knowledge_point_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_knowledge_node(conn, knowledge_point_id)

    def list_knowledge_points(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.list_knowledge_nodes(conn)

    def find_knowledge_point_id(self, name: str) -> Optional[int]:
        with self._db.connection() as conn:
            return repo.find_knowledge_point_id(conn, name)
