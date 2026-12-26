from typing import Any, Dict, List, Optional


def find_user_by_account(conn: Any, account: str) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, account, password_hash, nickname, avatar_url, role
    FROM users
    WHERE account = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (account,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def create_user(conn: Any, account: str, password_hash: str, nickname: str, role: str) -> int:
    sql = """
    INSERT INTO users (account, password_hash, nickname, role, created_at, updated_at)
    VALUES (%s, %s, %s, %s, NOW(), NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (account, password_hash, nickname, role))
        return int(cursor.lastrowid)


def find_user_by_id(conn: Any, user_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, account, nickname, avatar_url, role,
           school, college, major, grade, class_name, real_name
    FROM users
    WHERE id = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def search_users_by_account(conn: Any, keyword: str, limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, account, nickname, avatar_url, role
    FROM users
    WHERE account LIKE %s
    ORDER BY id DESC
    LIMIT %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, ("%" + keyword + "%", limit))
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def update_user_role(conn: Any, account: str, role: str) -> int:
    sql = """
    UPDATE users
    SET role = %s, updated_at = NOW()
    WHERE account = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (role, account))
        return int(cursor.rowcount)


def update_user_role_by_id(conn: Any, user_id: int, role: str) -> int:
    sql = """
    UPDATE users
    SET role = %s, updated_at = NOW()
    WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (role, user_id))
        return int(cursor.rowcount)


def update_user_profile(conn: Any, user_id: int, payload: Dict[str, Any]) -> int:
    sql = """
    UPDATE users
    SET nickname = %s, avatar_url = %s, school = %s, college = %s, major = %s,
        grade = %s, class_name = %s, real_name = %s, updated_at = NOW()
    WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                payload.get("nickname", ""),
                payload.get("avatar_url", ""),
                payload.get("school", ""),
                payload.get("college", ""),
                payload.get("major", ""),
                payload.get("grade", ""),
                payload.get("class_name", ""),
                payload.get("real_name", ""),
                user_id,
            ),
        )
        return int(cursor.rowcount)


def list_students_basic(conn: Any) -> List[Dict[str, Any]]:
    sql = """
    SELECT id AS user_id, nickname, avatar_url
    FROM users
    WHERE role = 'student'
    ORDER BY id ASC
    """
    with conn.cursor() as cursor:
        cursor.execute(sql)
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_users_basics(conn: Any, user_ids: List[int]) -> List[Dict[str, Any]]:
    ids = sorted({int(item) for item in user_ids if item is not None})
    if not ids:
        return []
    placeholders = ", ".join(["%s"] * len(ids))
    sql = f"SELECT id, nickname, avatar_url, role FROM users WHERE id IN ({placeholders})"
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(ids))
        return list(cursor.fetchall())
