import json
from typing import Any, Dict, List, Optional, cast


def _post_columns() -> str:
    return """p.id, p.author_id, COALESCE(u.nickname, '') AS author_name, p.channel, p.course,
              p.title, p.content, p.reply_count, p.created_at"""


def list_forum_posts(conn: Any, channel: str = "", limit: int = 20) -> List[Dict[str, Any]]:
    sql = f"""
    SELECT {_post_columns()} FROM forum_posts p
    LEFT JOIN users u ON u.id = p.author_id
    WHERE p.status = 'published'
    """
    params: List[Any] = []
    if channel:
        sql += " AND p.channel = %s"
        params.append(channel)
    sql += " ORDER BY p.created_at DESC, p.id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
    return list(rows)


def get_forum_post(conn: Any, post_id: int) -> Optional[Dict[str, Any]]:
    sql = f"""
    SELECT {_post_columns()} FROM forum_posts p
    LEFT JOIN users u ON u.id = p.author_id
    WHERE p.id = %s AND p.status = 'published'
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (post_id,))
        return cursor.fetchone()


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


def create_reply(conn: Any, post_id: int, author_id: int, content: str) -> int:
    sql = """
    INSERT INTO forum_replies (post_id, author_id, content, status, created_at)
    VALUES (%s, %s, %s, 'published', NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (post_id, author_id, content))
        reply_id = int(cursor.lastrowid)
        cursor.execute(
            "UPDATE forum_posts SET reply_count = reply_count + 1, updated_at = NOW() WHERE id = %s",
            (post_id,),
        )
        return reply_id


def list_replies(conn: Any, post_id: int) -> List[Dict[str, Any]]:
    sql = """
    SELECT r.id, r.author_id, COALESCE(u.nickname, '') AS author_name, r.content, r.created_at
    FROM forum_replies r LEFT JOIN users u ON u.id = r.author_id
    WHERE r.post_id = %s AND r.status = 'published'
    ORDER BY r.created_at ASC, r.id ASC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (post_id,))
        return list(cursor.fetchall())


def _card_columns() -> str:
    return """c.id, c.author_id, COALESCE(u.nickname, '') AS author_name, c.source_post_id, c.title,
              c.summary, c.content, c.course, c.knowledge_point, c.tags, c.related_post_ids,
              c.source_refs, c.status, c.version, c.verification_status, c.ai_task_id,
              c.created_at, c.updated_at, c.confirmed_at"""


def _decode_card(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    for key in ("tags", "related_post_ids", "source_refs"):
        fallback: List[Any] = []
        value = row.get(key)
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                value = fallback
        row[key] = value if isinstance(value, list) else fallback
    return row


def get_card(conn: Any, card_id: int) -> Optional[Dict[str, Any]]:
    sql = f"""
    SELECT {_card_columns()} FROM knowledge_cards c
    LEFT JOIN users u ON u.id = c.author_id WHERE c.id = %s LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (card_id,))
        return _decode_card(cursor.fetchone())


def get_card_by_source(conn: Any, post_id: int) -> Optional[Dict[str, Any]]:
    sql = f"""
    SELECT {_card_columns()} FROM knowledge_cards c
    LEFT JOIN users u ON u.id = c.author_id WHERE c.source_post_id = %s LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (post_id,))
        return _decode_card(cursor.fetchone())


def list_public_cards(
    conn: Any, keyword: str = "", course: str = "", limit: int = 30
) -> List[Dict[str, Any]]:
    sql = f"SELECT {_card_columns()} FROM knowledge_cards c LEFT JOIN users u ON u.id = c.author_id WHERE c.status = 'published'"
    params: List[Any] = []
    if course:
        sql += " AND c.course = %s"
        params.append(course)
    if keyword:
        like = f"%{keyword}%"
        sql += " AND (c.title LIKE %s OR c.summary LIKE %s OR c.content LIKE %s OR c.knowledge_point LIKE %s OR c.tags LIKE %s)"
        params.extend([like, like, like, like, like])
    sql += " ORDER BY c.updated_at DESC, c.id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        return [cast(Dict[str, Any], _decode_card(row)) for row in cursor.fetchall() if row]


def list_my_cards(conn: Any, author_id: int) -> List[Dict[str, Any]]:
    sql = f"""
    SELECT {_card_columns()} FROM knowledge_cards c LEFT JOIN users u ON u.id = c.author_id
    WHERE c.author_id = %s ORDER BY c.updated_at DESC, c.id DESC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (author_id,))
        return [cast(Dict[str, Any], _decode_card(row)) for row in cursor.fetchall() if row]


def create_card(conn: Any, author_id: int, payload: Dict[str, Any]) -> int:
    sql = """
    INSERT INTO knowledge_cards
    (author_id, source_post_id, title, summary, content, course, knowledge_point, tags, related_post_ids,
     source_refs, status, version, ai_task_id, verification_status, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'draft', 1, %s, 'AI_GENERATED', NOW(), NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                author_id,
                payload["source_post_id"],
                payload["title"],
                payload["summary"],
                payload["content"],
                payload["course"],
                payload["knowledge_point"],
                json.dumps(payload["tags"], ensure_ascii=False),
                json.dumps(payload["related_post_ids"], ensure_ascii=False),
                json.dumps(payload["source_refs"], ensure_ascii=False),
                payload["ai_task_id"],
            ),
        )
        return int(cursor.lastrowid)


def update_card_draft(
    conn: Any, card_id: int, payload: Dict[str, Any], version: int, ai_task_id: Optional[int]
) -> None:
    sql = """
    UPDATE knowledge_cards SET title = %s, summary = %s, content = %s, course = %s, knowledge_point = %s,
        tags = %s, related_post_ids = %s, source_refs = %s, status = 'draft', version = %s, ai_task_id = %s,
        verification_status = 'AI_GENERATED', confirmed_at = NULL, updated_at = NOW() WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                payload["title"],
                payload["summary"],
                payload["content"],
                payload["course"],
                payload["knowledge_point"],
                json.dumps(payload["tags"], ensure_ascii=False),
                json.dumps(payload["related_post_ids"], ensure_ascii=False),
                json.dumps(payload["source_refs"], ensure_ascii=False),
                version,
                ai_task_id,
                card_id,
            ),
        )


def update_card_fields(
    conn: Any, card_id: int, fields: Dict[str, Any], version: int, status: str, verification_status: str
) -> None:
    sql = """
    UPDATE knowledge_cards SET title = %s, summary = %s, content = %s, course = %s, knowledge_point = %s,
        tags = %s, version = %s, status = %s, verification_status = %s,
        confirmed_at = CASE WHEN %s = 'published' THEN COALESCE(confirmed_at, NOW()) ELSE NULL END,
        updated_at = NOW() WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                fields["title"],
                fields["summary"],
                fields["content"],
                fields["course"],
                fields["knowledge_point"],
                json.dumps(fields["tags"], ensure_ascii=False),
                version,
                status,
                verification_status,
                status,
                card_id,
            ),
        )


def insert_card_revision(
    conn: Any, card_id: int, version: int, fields: Dict[str, Any], change_type: str, changed_by: int
) -> None:
    sql = """
    INSERT INTO knowledge_card_revisions
    (card_id, version, title, summary, content, course, knowledge_point, tags, change_type, changed_by, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                card_id,
                version,
                fields["title"],
                fields["summary"],
                fields["content"],
                fields["course"],
                fields["knowledge_point"],
                json.dumps(fields.get("tags", []), ensure_ascii=False),
                change_type,
                changed_by,
            ),
        )


def list_card_revisions(conn: Any, card_id: int) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, version, title, summary, change_type, changed_by, created_at
    FROM knowledge_card_revisions WHERE card_id = %s ORDER BY version DESC, id DESC LIMIT 20
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (card_id,))
        return list(cursor.fetchall())


def get_posts_by_ids(conn: Any, post_ids: List[int]) -> List[Dict[str, Any]]:
    if not post_ids:
        return []
    placeholders = ", ".join(["%s"] * len(post_ids))
    sql = f"""
    SELECT id, title, channel, course, author_id FROM forum_posts
    WHERE id IN ({placeholders}) AND status = 'published' ORDER BY id DESC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(post_ids))
        return list(cursor.fetchall())


def search_related_posts(
    conn: Any, keywords: List[str], exclude_id: Optional[int], limit: int = 4
) -> List[Dict[str, Any]]:
    cleaned = [str(word).strip()[:64] for word in keywords if str(word).strip()][:8]
    if not cleaned:
        return []
    clauses: List[str] = []
    params: List[Any] = []
    for word in cleaned:
        clauses.append("(title LIKE %s OR content LIKE %s OR course LIKE %s)")
        like = f"%{word}%"
        params.extend([like, like, like])
    sql = "SELECT id, title, channel, course, author_id FROM forum_posts WHERE status = 'published'"
    if exclude_id is not None:
        sql += " AND id <> %s"
        params.append(exclude_id)
    sql += " AND (" + " OR ".join(clauses) + ") ORDER BY created_at DESC, id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        return list(cursor.fetchall())


def search_published_cards(conn: Any, query: str = "", limit: int = 3) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, title, summary, course, knowledge_point, version, verification_status, updated_at
    FROM knowledge_cards WHERE status = 'published'
    """
    params: List[Any] = []
    if query.strip():
        like = f"%{query.strip()}%"
        sql += " AND (title LIKE %s OR summary LIKE %s OR content LIKE %s OR knowledge_point LIKE %s OR tags LIKE %s OR course LIKE %s)"
        params.extend([like, like, like, like, like, like])
    sql += " ORDER BY updated_at DESC, id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        return list(cursor.fetchall())
