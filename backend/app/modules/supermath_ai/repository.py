import json
from typing import Any, Dict, List, Optional


def get_user_ai_setting(conn: Any, user_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT user_id, base_url, api_key_encrypted, api_key_hint, model, enabled, created_at, updated_at
    FROM user_ai_settings
    WHERE user_id = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def upsert_user_ai_setting(
    conn: Any,
    user_id: int,
    base_url: str,
    api_key_encrypted: str,
    api_key_hint: str,
    model: str,
    enabled: bool,
) -> None:
    sql = """
    INSERT INTO user_ai_settings
    (user_id, base_url, api_key_encrypted, api_key_hint, model, enabled, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
    ON DUPLICATE KEY UPDATE
        base_url = VALUES(base_url),
        api_key_encrypted = VALUES(api_key_encrypted),
        api_key_hint = VALUES(api_key_hint),
        model = VALUES(model),
        enabled = VALUES(enabled),
        updated_at = NOW()
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, base_url, api_key_encrypted, api_key_hint, model, 1 if enabled else 0))


def delete_user_ai_setting(conn: Any, user_id: int) -> None:
    with conn.cursor() as cursor:
        cursor.execute("DELETE FROM user_ai_settings WHERE user_id = %s", (user_id,))


def _decode_json(value: Any, fallback: Any) -> Any:
    if value is None or value == "":
        return fallback
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def insert_ai_task(
    conn: Any,
    user_id: int,
    scene: str,
    task_type: str,
    source_type: str,
    source_id: Optional[int],
    provider_source: str,
    model: str,
    prompt_version: str,
    status: str,
    verification_status: str,
    request_excerpt: str,
    output_text: Optional[str],
    output_json: Optional[Dict[str, Any]],
    evidence: List[Dict[str, Any]],
    error_message: str,
    latency_ms: int,
) -> int:
    sql = """
    INSERT INTO ai_tasks
    (user_id, scene, task_type, source_type, source_id, provider_source, model, prompt_version, status,
     verification_status, request_excerpt, output_text, output_json, evidence, error_message, latency_ms, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                user_id,
                scene,
                task_type,
                source_type,
                source_id,
                provider_source,
                model,
                prompt_version,
                status,
                verification_status,
                request_excerpt,
                output_text,
                json.dumps(output_json, ensure_ascii=False) if output_json is not None else None,
                json.dumps(evidence, ensure_ascii=False),
                error_message[:255],
                max(0, int(latency_ms)),
            ),
        )
        return int(cursor.lastrowid)


def _decode_task(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    row["output_json"] = _decode_json(row.get("output_json"), None)
    row["evidence"] = _decode_json(row.get("evidence"), [])
    return row


def get_latest_ai_task(
    conn: Any, user_id: int, scene: str, task_type: str, source_type: str, source_id: Optional[int]
) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, user_id, scene, task_type, source_type, source_id, provider_source, model, status,
           verification_status, output_text, output_json, evidence, error_message, latency_ms, created_at
    FROM ai_tasks
    WHERE user_id = %s AND scene = %s AND task_type = %s AND source_type = %s AND source_id = %s
      AND status = 'succeeded'
    ORDER BY id DESC LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, scene, task_type, source_type, source_id))
        return _decode_task(cursor.fetchone())


def list_ai_tasks(conn: Any, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, user_id, scene, task_type, source_type, source_id, provider_source, model, status,
           verification_status, evidence, latency_ms, created_at
    FROM ai_tasks WHERE user_id = %s ORDER BY id DESC LIMIT %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, limit))
        rows = cursor.fetchall()
    return [decoded for row in rows if (decoded := _decode_task(row)) is not None]


def get_overview(conn: Any, user_id: int) -> Dict[str, Any]:
    with conn.cursor() as cursor:
        cursor.execute(
            """SELECT id, title, error_tag, error_detail, knowledge_point, knowledge_point_id,
                      occurrence_count, confidence, confirmation_status, source_scene, updated_at
               FROM learning_mistakes WHERE user_id = %s
               ORDER BY occurrence_count DESC, updated_at DESC, id DESC LIMIT 3""",
            (user_id,),
        )
        mistakes = list(cursor.fetchall())
        cursor.execute(
            """SELECT id, topic, phase, status, summary, updated_at, created_at, finished_at
               FROM study_sessions WHERE user_id = %s ORDER BY updated_at DESC, id DESC LIMIT 3""",
            (user_id,),
        )
        sessions = list(cursor.fetchall())
        cursor.execute(
            """SELECT id, title, summary, course, knowledge_point, version, verification_status, updated_at
               FROM knowledge_cards WHERE status = 'published' ORDER BY updated_at DESC, id DESC LIMIT 3"""
        )
        cards = list(cursor.fetchall())
        cursor.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(CASE WHEN confirmation_status = 'pending' THEN 1 ELSE 0 END), 0) AS pending,
                      COALESCE(SUM(CASE WHEN occurrence_count >= 2 THEN 1 ELSE 0 END), 0) AS repeated
               FROM learning_mistakes WHERE user_id = %s""",
            (user_id,),
        )
        mistake_stats = cursor.fetchone() or {"total": 0, "pending": 0, "repeated": 0}
        cursor.execute(
            """SELECT COUNT(*) AS completed FROM study_sessions WHERE user_id = %s AND status = 'completed'""",
            (user_id,),
        )
        completed = cursor.fetchone() or {"completed": 0}
        cursor.execute("SELECT COUNT(*) AS published FROM knowledge_cards WHERE status = 'published'")
        published = cursor.fetchone() or {"published": 0}
        cursor.execute(
            """SELECT id, title, deadline, status FROM questions
               WHERE status = 'published' AND deadline >= NOW() ORDER BY deadline DESC, id DESC LIMIT 1"""
        )
        question = cursor.fetchone()
        submission = None
        if question:
            cursor.execute(
                """SELECT id, status, score, submit_time FROM submissions
                   WHERE question_id = %s AND student_id = %s LIMIT 1""",
                (question["id"], user_id),
            )
            submission = cursor.fetchone()
    return {
        "mistakes": mistakes,
        "sessions": sessions,
        "cards": cards,
        "stats": {
            "mistakes_total": int(mistake_stats.get("total") or 0),
            "mistakes_pending": int(mistake_stats.get("pending") or 0),
            "repeated_mistakes": int(mistake_stats.get("repeated") or 0),
            "sessions_completed": int(completed.get("completed") or 0),
            "cards_published": int(published.get("published") or 0),
        },
        "weekly": {"question": question, "submission": submission},
    }
