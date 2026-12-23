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


def find_knowledge_point_by_name(conn: Any, name: str) -> Optional[int]:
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


def find_existing_mistake(
    conn: Any, user_id: int, error_tag: str, knowledge_point_id: Optional[int], knowledge_point: str
) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, occurrence_count FROM learning_mistakes
    WHERE user_id = %s AND error_tag = %s AND knowledge_point = %s
      AND ((knowledge_point_id = %s) OR (knowledge_point_id IS NULL AND %s IS NULL))
    ORDER BY id ASC LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, error_tag, knowledge_point, knowledge_point_id, knowledge_point_id))
        return cursor.fetchone()


def update_mistake_occurrence(
    conn: Any,
    mistake_id: int,
    *,
    error_detail: str,
    confidence: str,
    knowledge_point_id: Optional[int],
    student_step: Optional[str],
) -> None:
    sql = """
    UPDATE learning_mistakes
    SET occurrence_count = occurrence_count + 1,
        error_detail = %s,
        confidence = %s,
        knowledge_point_id = COALESCE(%s, knowledge_point_id),
        student_step = COALESCE(%s, student_step),
        last_seen_at = NOW(),
        updated_at = NOW()
    WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (error_detail, confidence, knowledge_point_id, student_step, mistake_id))


def insert_mistake(
    conn: Any,
    user_id: int,
    *,
    source_scene: str,
    source_type: str,
    source_id: Optional[int],
    ai_task_id: Optional[int],
    knowledge_point_id: Optional[int],
    knowledge_point: str,
    title: str,
    question_snapshot: Optional[str],
    student_step: Optional[str],
    error_tag: str,
    error_detail: str,
    confidence: str,
) -> int:
    sql = """
    INSERT INTO learning_mistakes
    (user_id, knowledge_point_id, knowledge_point, source_scene, source_type, source_id, ai_task_id,
     title, question_snapshot, student_step, error_tag, error_detail, confidence, confirmation_status,
     verification_status, occurrence_count, created_at, updated_at, last_seen_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending', 'AI_GENERATED', 1,
            NOW(), NOW(), NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                user_id,
                knowledge_point_id,
                knowledge_point,
                source_scene,
                source_type,
                source_id,
                ai_task_id,
                title,
                question_snapshot,
                student_step,
                error_tag,
                error_detail,
                confidence,
            ),
        )
        return int(cursor.lastrowid)


def _mistake_columns() -> str:
    return """id, user_id, knowledge_point_id, knowledge_point, source_scene, source_type, source_id,
              title, error_tag, error_detail, confidence, confirmation_status, verification_status,
              occurrence_count, student_step, question_snapshot, created_at, updated_at, last_seen_at"""


def get_mistake(conn: Any, mistake_id: int) -> Optional[Dict[str, Any]]:
    with conn.cursor() as cursor:
        cursor.execute(f"SELECT {_mistake_columns()} FROM learning_mistakes WHERE id = %s", (mistake_id,))
        return cursor.fetchone()


def list_mistakes(
    conn: Any, user_id: int, knowledge_point_id: Optional[int] = None, limit: int = 50
) -> List[Dict[str, Any]]:
    sql = f"SELECT {_mistake_columns()} FROM learning_mistakes WHERE user_id = %s"
    params: List[Any] = [user_id]
    if knowledge_point_id is not None:
        sql += " AND knowledge_point_id = %s"
        params.append(knowledge_point_id)
    sql += " ORDER BY occurrence_count DESC, updated_at DESC, id DESC LIMIT %s"
    params.append(limit)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        return list(cursor.fetchall())


def retrieve_mistakes(
    conn: Any, user_id: int, knowledge_point_id: Optional[int], knowledge_point: str, limit: int = 6
) -> List[Dict[str, Any]]:
    keyword = f"%{knowledge_point.strip()}%" if knowledge_point.strip() else "%"
    sql = f"""
    SELECT {_mistake_columns()} FROM learning_mistakes
    WHERE user_id = %s
      AND (knowledge_point_id = %s OR error_tag LIKE %s OR knowledge_point LIKE %s
           OR title LIKE %s OR error_detail LIKE %s)
    ORDER BY (confirmation_status = 'confirmed') DESC, occurrence_count DESC, updated_at DESC, id DESC
    LIMIT %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, knowledge_point_id, keyword, keyword, keyword, keyword, limit))
        return list(cursor.fetchall())


def update_mistake_confirmation(
    conn: Any, mistake_id: int, status: str, error_tag: Optional[str], error_detail: Optional[str]
) -> None:
    sql = """
    UPDATE learning_mistakes
    SET confirmation_status = %s,
        error_tag = COALESCE(%s, error_tag),
        error_detail = COALESCE(%s, error_detail),
        updated_at = NOW()
    WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (status, error_tag, error_detail, mistake_id))


def list_knowledge_points(conn: Any) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, parent_id, course, name, description, difficulty, sort_order, status
    FROM knowledge_nodes ORDER BY sort_order ASC, id ASC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql)
        return list(cursor.fetchall())
