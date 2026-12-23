import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.modules.weekly_practice.models import QuestionModel, SubmissionModel


def insert_question(conn: Any, question: QuestionModel) -> int:
    sql = """
    INSERT INTO questions
    (teacher_id, title, content, image_urls, max_score, deadline, status, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                question.teacher_id,
                question.title,
                question.content,
                json.dumps(question.image_urls, ensure_ascii=False),
                Decimal(question.max_score),
                question.deadline,
                question.status,
            ),
        )
        return int(cursor.lastrowid)


def get_current_active_question(conn: Any, now: datetime) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, teacher_id, title, content, image_urls, max_score, deadline, status
    FROM questions
    WHERE status = 'published' AND deadline >= %s
    ORDER BY deadline DESC, id DESC
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (now,))
        result: Optional[Dict[str, Any]] = cursor.fetchone()
    if not result:
        return None
    result["image_urls"] = json.loads(result["image_urls"] or "[]")
    return result


def insert_submission(conn: Any, submission: SubmissionModel) -> int:
    sql = """
    INSERT INTO submissions
    (question_id, student_id, answer_image_urls, answer_text, submit_time, score, teacher_comment, status)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    with conn.cursor() as cursor:
        cursor.execute(
            sql,
            (
                submission.question_id,
                submission.student_id,
                json.dumps(submission.answer_image_urls, ensure_ascii=False),
                submission.answer_text,
                submission.submit_time,
                submission.score,
                submission.teacher_comment,
                submission.status,
            ),
        )
        return int(cursor.lastrowid)


def _decode_submission(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    row["answer_image_urls"] = json.loads(row["answer_image_urls"] or "[]")
    return row


def find_submission_by_student(conn: Any, question_id: int, student_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, question_id, student_id, answer_image_urls, answer_text, submit_time, score, teacher_comment, status
    FROM submissions
    WHERE question_id = %s AND student_id = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (question_id, student_id))
        return _decode_submission(cursor.fetchone())


def get_submissions_by_question(
    conn: Any, question_id: int, status: Optional[str] = None
) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, question_id, student_id, answer_image_urls, answer_text, submit_time, score, teacher_comment, status
    FROM submissions
    WHERE question_id = %s
    """
    params: List[Any] = [question_id]
    if status:
        sql += " AND status = %s"
        params.append(status)
    sql += " ORDER BY submit_time ASC, id ASC"
    with conn.cursor() as cursor:
        cursor.execute(sql, tuple(params))
        rows: List[Dict[str, Any]] = cursor.fetchall()
    for row in rows:
        row["answer_image_urls"] = json.loads(row["answer_image_urls"] or "[]")
    return rows


def get_submission_with_question(conn: Any, submission_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT s.id, s.student_id, s.question_id, s.score, s.status, q.max_score
    FROM submissions s
    JOIN questions q ON q.id = s.question_id
    WHERE s.id = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (submission_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def get_submission_by_id(conn: Any, submission_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, question_id, student_id, answer_image_urls, answer_text, submit_time, score, teacher_comment, status
    FROM submissions
    WHERE id = %s
    LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (submission_id,))
        return _decode_submission(cursor.fetchone())


def lock_submission_score(conn: Any, submission_id: int) -> Optional[Dict[str, Any]]:
    with conn.cursor() as cursor:
        cursor.execute("SELECT score FROM submissions WHERE id = %s FOR UPDATE", (submission_id,))
        row: Optional[Dict[str, Any]] = cursor.fetchone()
        return row


def update_submission_grade(conn: Any, submission_id: int, score: Decimal, teacher_comment: str) -> int:
    sql = """
    UPDATE submissions
    SET score = %s, teacher_comment = %s, status = 'graded', graded_at = NOW()
    WHERE id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (score, teacher_comment, submission_id))
        return int(cursor.rowcount)


def apply_score_delta(conn: Any, user_id: int, delta: Decimal) -> None:
    sql = """
    INSERT INTO student_scores (user_id, total_score, updated_at)
    VALUES (%s, %s, NOW())
    ON DUPLICATE KEY UPDATE
        total_score = total_score + VALUES(total_score),
        updated_at = NOW()
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (user_id, delta))


def get_student_submission_stats(conn: Any, student_id: int) -> Dict[str, int]:
    sql = """
    SELECT COUNT(*) AS submitted_count,
           COALESCE(SUM(CASE WHEN status = 'graded' THEN 1 ELSE 0 END), 0) AS graded_count
    FROM submissions
    WHERE student_id = %s
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (student_id,))
        row = cursor.fetchone() or {"submitted_count": 0, "graded_count": 0}
    return {
        "submitted_count": int(row["submitted_count"] or 0),
        "graded_count": int(row["graded_count"] or 0),
    }


def get_weekly_graded_summary(conn: Any) -> List[Dict[str, Any]]:
    sql = """
    SELECT
        s.student_id,
        SUM(s.score) AS week_score,
        MIN(s.submit_time) AS first_submit_time,
        MAX(s.question_id) AS question_id,
        MAX(s.teacher_comment) AS teacher_comment
    FROM submissions s
    JOIN questions q ON q.id = s.question_id
    WHERE s.status = 'graded'
      AND YEARWEEK(q.deadline, 1) = YEARWEEK(NOW(), 1)
    GROUP BY s.student_id
    """
    with conn.cursor() as cursor:
        cursor.execute(sql)
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_score_totals(conn: Any) -> List[Dict[str, Any]]:
    with conn.cursor() as cursor:
        cursor.execute("SELECT user_id, total_score FROM student_scores")
        rows: List[Dict[str, Any]] = cursor.fetchall()
        return rows


def get_question_by_id(conn: Any, question_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT id, teacher_id, title, content, image_urls, max_score, deadline, status
    FROM questions WHERE id = %s LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (question_id,))
        row = cursor.fetchone()
    if row:
        row["image_urls"] = json.loads(row["image_urls"] or "[]")
    return row


def get_student_submission_with_question(
    conn: Any, submission_id: int, student_id: int
) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT s.id, s.question_id, s.student_id, s.answer_image_urls, s.answer_text, s.submit_time,
           s.score, s.teacher_comment, s.status, q.title AS question_title, q.content AS question_content,
           q.max_score AS question_max_score
    FROM submissions s JOIN questions q ON q.id = s.question_id
    WHERE s.id = %s AND s.student_id = %s LIMIT 1
    """
    with conn.cursor() as cursor:
        cursor.execute(sql, (submission_id, student_id))
        row = cursor.fetchone()
    if not row:
        return None
    row["answer_image_urls"] = json.loads(row["answer_image_urls"] or "[]")
    row["answer_text"] = row.get("answer_text") or ""
    return row
