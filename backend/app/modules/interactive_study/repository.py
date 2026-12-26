import json
from typing import Any, Dict, List, Optional


def create_session(
    conn: Any, user_id: int, knowledge_point_id: int, question_id: Optional[int], topic: str, course: str
) -> int:
    sql = """
    INSERT INTO study_sessions
    (user_id, knowledge_point_id, question_id, topic, course, phase, status, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, 'understand', 'active', NOW(), NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, knowledge_point_id, question_id, topic, course))
        return int(cursor.lastrowid)


def _decode_session(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    value = row.get("recommendation_json")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = []
    row["recommendations"] = value if isinstance(value, list) else []
    return row


def get_session(conn: Any, session_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, user_id, knowledge_point_id, question_id, topic, course, phase, status, summary,
           recommendation_json, created_at, updated_at, finished_at
    FROM study_sessions WHERE id = %s
    """
    params: List[Any] = [session_id]
    if user_id is not None:
        sql += " AND user_id = %s"
        params.append(user_id)
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        return _decode_session(cursor.fetchone())


def list_sessions(conn: Any, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, knowledge_point_id, topic, course, phase, status, summary, created_at, updated_at, finished_at
    FROM study_sessions WHERE user_id = %s ORDER BY updated_at DESC, id DESC LIMIT %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, limit))
        return list(cursor.fetchall())


def update_session_phase(conn: Any, session_id: int, phase: str) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            "UPDATE study_sessions SET phase = %s, updated_at = NOW() WHERE id = %s", (phase, session_id)
        )


def finish_session(
    conn: Any, session_id: int, status: str, summary: Optional[str], recommendations: List[Dict[str, Any]]
) -> None:
    sql = """
    UPDATE study_sessions SET status = %s, summary = %s, recommendation_json = %s,
        finished_at = NOW(), updated_at = NOW() WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (status, summary, json.dumps(recommendations, ensure_ascii=False), session_id))


def insert_step(
    conn: Any,
    session_id: int,
    user_id: int,
    role: str,
    kind: str,
    content: str,
    image_urls: Optional[List[str]] = None,
    hint_level: int = 0,
    verdict: str = "",
    next_action: str = "continue",
    verification_status: str = "AI_GENERATED",
    meta: Optional[Dict[str, Any]] = None,
) -> int:
    sql = """
    INSERT INTO study_steps
    (session_id, user_id, role, kind, content, image_urls, hint_level, verdict, next_action,
     verification_status, meta, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                session_id,
                user_id,
                role,
                kind,
                content,
                json.dumps(image_urls or [], ensure_ascii=False),
                max(0, int(hint_level)),
                verdict,
                next_action,
                verification_status,
                json.dumps(meta or {}, ensure_ascii=False),
            ),
        )
        return int(cursor.lastrowid)


def list_steps(conn: Any, session_id: int) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, role, kind, content, image_urls, hint_level, verdict, next_action,
           verification_status, meta, created_at
    FROM study_steps WHERE session_id = %s ORDER BY id ASC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (session_id,))
        rows = cursor.fetchall()
    for row in rows:
        for key, fallback in (("image_urls", []), ("meta", {})):
            value = row.get(key)
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError:
                    value = fallback
            row[key] = value if isinstance(value, type(fallback)) else fallback
    return list(rows)


def count_attempts(conn: Any, session_id: int) -> int:
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS total FROM study_steps WHERE session_id = %s AND role = 'student' AND kind = 'attempt'",
            (session_id,),
        )
        row = cursor.fetchone() or {"total": 0}
        return int(row["total"] or 0)


def max_hint_level(conn: Any, session_id: int) -> int:
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT COALESCE(MAX(hint_level), 0) AS level FROM study_steps WHERE session_id = %s AND role = 'ai' AND kind = 'hint'",
            (session_id,),
        )
        row = cursor.fetchone() or {"level": 0}
        return int(row["level"] or 0)


def count_completed_sessions(conn: Any, user_id: int) -> int:
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS completed FROM study_sessions WHERE user_id = %s AND status = 'completed'",
            (user_id,),
        )
        row = cursor.fetchone() or {}
    return int(row.get("completed") or 0)


def get_last_student_content(conn: Any, session_id: int) -> str:
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT content FROM study_steps WHERE session_id = %s AND role = 'student' AND kind = 'attempt' ORDER BY id DESC LIMIT 1",
            (session_id,),
        )
        row = cursor.fetchone()
        return str(row["content"]) if row else ""
