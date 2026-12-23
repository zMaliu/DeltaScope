from typing import Any, Dict, Optional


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
