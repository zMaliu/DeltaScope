from typing import Any, Dict, List, Optional


def insert_learning_event(
    conn: Any,
    user_id: int,
    event_type: str,
    target_type: str = "",
    target_id: Optional[int] = None,
) -> int:
    sql = """
    INSERT INTO learning_events (user_id, event_type, target_type, target_id, created_at)
    VALUES (%s, %s, %s, %s, NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, event_type, target_type, target_id))
        return int(cursor.lastrowid)


def get_learning_event_counts(conn: Any, user_id: int) -> Dict[str, int]:
    sql = """
    SELECT event_type, COUNT(*) AS count
    FROM learning_events
    WHERE user_id = %s
    GROUP BY event_type
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id,))
        rows: List[Dict[str, Any]] = cursor.fetchall()
    return {row["event_type"]: int(row["count"]) for row in rows}
