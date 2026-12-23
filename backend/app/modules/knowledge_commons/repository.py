from typing import Any, Dict, List, Optional


def list_forum_posts(conn: Any, channel: str = "", limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, author_id, channel, course, title, content, reply_count, created_at
    FROM forum_posts
    WHERE status = 'published'
    """
    params: List[Any] = []
    if channel:
        sql += " AND channel = %s"
        params.append(channel)
    sql += " ORDER BY created_at DESC, id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_forum_post(conn: Any, post_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, author_id, channel, course, title, content, reply_count, created_at
    FROM forum_posts
    WHERE id = %s AND status = 'published'
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (post_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def create_forum_post(conn: Any, author_id: int, payload: Dict[str, Any]) -> int:
    sql = """
    INSERT INTO forum_posts (author_id, channel, course, title, content, status, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, 'published', NOW(), NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                author_id,
                payload.get("channel", "qa"),
                payload.get("course", ""),
                payload["title"],
                payload["content"],
            ),
        )
        return int(cursor.lastrowid)
