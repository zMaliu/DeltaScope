from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal

from app.modules.learning_archive.service import LearningArchiveService
from app.read_models.learning_insights import LearningInsightsService


class FakeDb:
    @contextmanager
    def connection(self):
        yield object()

    @contextmanager
    def transaction(self):
        yield object()


class FakeAssessment:
    def __init__(self, weekly=None, totals=None, stats=None):
        self.weekly = weekly or []
        self.totals = totals or {}
        self.stats = stats or {"submitted_count": 0, "graded_count": 0}

    def get_student_submission_stats(self, student_id):
        return self.stats

    def get_weekly_graded_summary(self):
        return self.weekly

    def get_total_score_map(self):
        return self.totals


class FakeIdentity:
    def __init__(self, students):
        self.students = students

    def list_student_basics(self):
        return self.students


class FakeArchive:
    def __init__(self, counts=None):
        self.counts = counts or {}

    def get_event_counts(self, user_id):
        return self.counts


def test_ranking_composes_identity_and_assessment_in_stable_order():
    students = [
        {"user_id": 1, "nickname": "甲", "avatar_url": ""},
        {"user_id": 2, "nickname": "乙", "avatar_url": None},
        {"user_id": 3, "nickname": "丙", "avatar_url": ""},
    ]
    weekly = [
        {
            "student_id": 2,
            "week_score": Decimal("8.00"),
            "first_submit_time": datetime(2026, 1, 2, 9, 0),
            "question_id": 5,
            "teacher_comment": "good",
        },
        {
            "student_id": 1,
            "week_score": Decimal("8.00"),
            "first_submit_time": datetime(2026, 1, 1, 9, 0),
            "question_id": 4,
            "teacher_comment": "ok",
        },
    ]
    service = LearningInsightsService(
        FakeArchive(), FakeAssessment(weekly, {2: Decimal("18.00")}), FakeIdentity(students)
    )
    rows = service.get_ranking(10)
    assert [row["user_id"] for row in rows] == [1, 2, 3]
    assert rows[0]["total_score"] == Decimal(0)
    assert rows[1]["total_score"] == Decimal("18.00")
    assert rows[2]["week_score"] == Decimal(0)
    assert rows[2]["question_id"] is None and rows[2]["teacher_comment"] is None
    assert [row["user_id"] for row in service.get_ranking(2)] == [1, 2]


def test_dashboard_returns_structured_stats_and_keeps_dimension_copy():
    assessment = FakeAssessment(stats={"submitted_count": 3, "graded_count": 2})
    service = LearningInsightsService(
        FakeArchive({"forum_post": 2, "resource_view": 1}), assessment, FakeIdentity([])
    )
    data = service.get_dashboard(9)
    assert data["stats"] == {"submitted": 3, "graded": 2, "forum_posts": 2, "resource_views": 1}
    assert data["dimensions"][0] == {"label": "每周一题", "value": "3 次提交", "percent": 75}
    assert data["dimensions"][1]["percent"] == 50
    assert data["dimensions"][2]["value"] == "2 次发帖"


def test_record_activity_uses_caller_transaction_when_connection_is_supplied(monkeypatch):
    from app.modules.learning_archive import repository as insight_repo

    seen = []
    monkeypatch.setattr(
        insight_repo,
        "insert_learning_event",
        lambda conn, user_id, event_type, target_type, target_id: seen.append(
            (conn, user_id, event_type, target_type, target_id)
        )
        or 88,
    )
    service = LearningArchiveService(FakeDb())
    conn = object()
    assert service.record_activity(5, "forum_post", "forum_post", 6, conn=conn) == 88
    assert seen == [(conn, 5, "forum_post", "forum_post", 6)]
