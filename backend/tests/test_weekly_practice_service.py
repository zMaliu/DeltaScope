from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from app.modules.weekly_practice import repository as assessment_repo
from app.modules.weekly_practice import service as assessment_service_module
from app.modules.weekly_practice.service import WeeklyPracticeService


class FakeDb:
    def __init__(self):
        self.conn = object()

    @contextmanager
    def connection(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


def _patch_grade_repo(monkeypatch, previous_score):
    calls = {}
    monkeypatch.setattr(
        assessment_repo,
        "get_submission_with_question",
        lambda conn, submission_id: {"max_score": Decimal("10"), "student_id": 7},
    )
    monkeypatch.setattr(
        assessment_repo, "lock_submission_score", lambda conn, submission_id: {"score": previous_score}
    )

    def fake_update(conn, submission_id, score, comment):
        calls["update"] = (submission_id, score, comment)
        return 1

    def fake_delta(conn, user_id, delta):
        calls["delta"] = (user_id, delta)

    monkeypatch.setattr(assessment_repo, "update_submission_grade", fake_update)
    monkeypatch.setattr(assessment_repo, "apply_score_delta", fake_delta)
    return calls


def test_first_grade_adds_full_score_and_regrade_applies_only_delta(monkeypatch):
    service = WeeklyPracticeService(FakeDb())
    first = _patch_grade_repo(monkeypatch, None)
    result = service.grade_student_answer({"submission_id": 9, "score": Decimal("7"), "teacher_comment": ""})
    assert first["delta"] == (7, Decimal("7"))
    assert first["update"][0:2] == (9, Decimal("7"))
    assert result == {"submission_id": 9, "score": "7"}

    regrade = _patch_grade_repo(monkeypatch, Decimal("4"))
    service.grade_student_answer({"submission_id": 9, "score": Decimal("7"), "teacher_comment": "补充分"})
    assert regrade["delta"] == (7, Decimal("3"))
    assert regrade["update"] == (9, Decimal("7"), "补充分")


def test_grade_rejects_missing_submission_and_score_over_max(monkeypatch):
    service = WeeklyPracticeService(FakeDb())
    monkeypatch.setattr(assessment_repo, "get_submission_with_question", lambda conn, submission_id: None)
    with pytest.raises(ValueError, match="作答记录不存在"):
        service.grade_student_answer({"submission_id": 9, "score": Decimal("7")})
    monkeypatch.setattr(
        assessment_repo,
        "get_submission_with_question",
        lambda conn, submission_id: {"max_score": Decimal("10"), "student_id": 7},
    )
    with pytest.raises(ValueError, match="不能超过题目满分"):
        service.grade_student_answer({"submission_id": 9, "score": Decimal("11")})


def test_grading_update_is_routed_through_repository_not_inline_sql():
    source = open(assessment_service_module.__file__, encoding="utf-8").read()
    assert "UPDATE submissions" not in source
    assert "student_scores" not in source


def test_submit_answer_requires_current_question_and_unique_submission(monkeypatch):
    now = datetime(2026, 1, 10, 12, 0, 0)
    service = WeeklyPracticeService(FakeDb(), now=lambda: now)
    monkeypatch.setattr(assessment_repo, "get_current_active_question", lambda conn, at: None)
    with pytest.raises(ValueError, match="当前题目不可提交"):
        service.submit_answer(5, {"question_id": 1, "image_urls": ["/uploads/a.jpg"]})

    deadline = now + timedelta(hours=1)
    question = {"id": 1, "deadline": deadline}
    monkeypatch.setattr(assessment_repo, "get_current_active_question", lambda conn, at: question)
    monkeypatch.setattr(assessment_repo, "find_submission_by_student", lambda conn, qid, sid: None)

    def fake_insert(conn, submission):
        assert submission.student_id == 5
        assert submission.submit_time == now
        return 42

    monkeypatch.setattr(assessment_repo, "insert_submission", fake_insert)
    assert service.submit_answer(5, {"question_id": 1, "image_urls": [" /uploads/a.jpg "]}) == {
        "submission_id": 42
    }

    monkeypatch.setattr(assessment_repo, "find_submission_by_student", lambda conn, qid, sid: {"id": 1})
    with pytest.raises(ValueError, match="不能重复提交"):
        service.submit_answer(5, {"question_id": 1, "image_urls": ["/uploads/a.jpg"]})
