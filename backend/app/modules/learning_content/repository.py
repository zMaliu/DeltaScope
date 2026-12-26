from typing import Any, Dict, List, Optional


def list_resources(conn: Any, category: str = "", limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, category, course, title, summary, status, sort_order
    FROM learning_resources
    WHERE status IN ('published', 'planning')
    """
    params: List[Any] = []
    if category:
        sql += " AND category = %s"
        params.append(category)
    sql += " ORDER BY sort_order ASC, id ASC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_resource(conn: Any, resource_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, category, course, title, summary, status
    FROM learning_resources
    WHERE id = %s AND status IN ('published', 'planning')
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (resource_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def list_knowledge_nodes(conn: Any, course: str = "") -> List[Dict[str, Any]]:
    sql = """
    SELECT id, parent_id, course, name, description, difficulty, sort_order, status
    FROM knowledge_nodes
    WHERE 1 = 1
    """
    params: List[Any] = []
    if course:
        sql += " AND course = %s"
        params.append(course)
    sql += " ORDER BY sort_order ASC, id ASC"
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_knowledge_node(conn: Any, knowledge_point_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, parent_id, course, name, description, difficulty, sort_order, status
    FROM knowledge_nodes WHERE id = %s LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (knowledge_point_id,))
        return cursor.fetchone()


def find_knowledge_point_id(conn: Any, name: str) -> Optional[int]:
    cleaned = (name or "").strip()
    if not cleaned:
        return None
    sql = """
    SELECT id FROM knowledge_nodes
    WHERE name = %s OR %s LIKE CONCAT('%%', name, '%%')
    ORDER BY (name = %s) DESC, CHAR_LENGTH(name) DESC, id ASC
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (cleaned, cleaned, cleaned))
        row = cursor.fetchone()
        return int(row["id"]) if row else None
