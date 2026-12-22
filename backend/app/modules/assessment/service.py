from datetime import datetime
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from app.core.clock import system_clock
from app.core.database import Database
from app.modules.assessment import repository as repo
from app.modules.assessment.models import QuestionModel, SubmissionModel
from app.modules.assessment.schemas import (
    AnswerSubmitRequest,
    GradeSubmitRequest,
    QuestionCreateRequest,
)


class AssessmentService:
    def __init__(self, db: Database, now: Optional[Callable[[], datetime]] = None) -> None:
        self._db = db
        self._now = now or system_clock

    def publish_weekly_question(self, teacher_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = QuestionCreateRequest(**payload)
        question = QuestionModel(
            id=None,
            teacher_id=teacher_id,
            title=request.title,
            content=request.content,
            image_urls=request.image_urls,
            max_score=Decimal(request.max_score),
            deadline=request.deadline,
            status="published",
        )
        with self._db.transaction() as conn:
            question_id = repo.insert_question(conn, question)
        return {"question_id": question_id}

    def get_current_question(self) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_current_active_question(conn, self._now())

    def submit_answer(self, student_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = AnswerSubmitRequest(**payload)
        now = self._now()
        with self._db.transaction() as conn:
            current = repo.get_current_active_question(conn, now)
            if not current or current["id"] != request.question_id:
                raise ValueError("当前题目不可提交")
            if now > current["deadline"]:
                raise ValueError("已超过截止时间")
            if repo.find_submission_by_student(conn, request.question_id, student_id):
                raise ValueError("本周已提交，不能重复提交")
            submission = SubmissionModel(
                id=None,
                question_id=request.question_id,
                student_id=student_id,
                answer_image_urls=request.image_urls,
                submit_time=now,
                score=None,
                teacher_comment=None,
                status="submitted",
            )
            submission_id = repo.insert_submission(conn, submission)
        return {"submission_id": submission_id}

    def fetch_student_result(self, question_id: int, student_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.find_submission_by_student(conn, question_id, student_id)

    def fetch_pending_submissions(self, question_id: int) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_submissions_by_question(conn, question_id, "submitted")

    def fetch_submission_detail(self, submission_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_submission_by_id(conn, submission_id)

    def grade_student_answer(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = GradeSubmitRequest(**payload)
        with self._db.transaction() as conn:
            target = repo.get_submission_with_question(conn, request.submission_id)
            if not target:
                raise ValueError("作答记录不存在")
            max_score = Decimal(target["max_score"])
            if request.score > max_score:
                raise ValueError("分数不能超过题目满分")
            current = repo.lock_submission_score(conn, request.submission_id)
            if not current:
                raise ValueError("作答记录不存在")
            previous_score = Decimal(current["score"] or 0)
            affected = repo.update_submission_grade(
                conn, request.submission_id, request.score, request.teacher_comment
            )
            if affected == 0:
                raise ValueError("批改更新失败")
            repo.apply_score_delta(conn, target["student_id"], request.score - previous_score)
        return {"submission_id": request.submission_id, "score": str(request.score)}

    def get_student_submission_stats(self, student_id: int) -> Dict[str, int]:
        with self._db.connection() as conn:
            return repo.get_student_submission_stats(conn, student_id)

    def get_weekly_graded_summary(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_weekly_graded_summary(conn)

    def get_total_score_map(self) -> Dict[int, Decimal]:
        with self._db.connection() as conn:
            rows = repo.get_score_totals(conn)
        return {int(row["user_id"]): Decimal(row["total_score"]) for row in rows}
