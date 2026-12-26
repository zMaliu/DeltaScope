from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from app.core.config import Settings
from app.core.errors import ApiError
from app.modules.supermath_ai import repository as ai_repo
from app.modules.supermath_ai import tasks
from app.modules.supermath_ai.service import SuperMathAiService, parse_json_object
from app.modules.weekly_practice import repository as weekly_repo
from app.modules.weekly_practice.service import WeeklyPracticeService


class FakeDb:
    @contextmanager
    def connection(self):
        yield object()

    @contextmanager
    def transaction(self):
        yield object()


class FakeClient:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def chat(self, config, messages, max_tokens=None):
        self.calls.append((config, messages, max_tokens))
        return self.content, 31


class FakeAi:
    def __init__(self):
        self.calls = []
        self.latest = None
        self.review_data = {
            "summary": "整体思路正确，但漏乘了因子 r。",
            "steps": [
                {"index": "1", "step": "写出极坐标换元", "assessment": "correct", "comment": "换元正确。"},
                {
                    "index": "2",
                    "step": "面积元素写成 dr dθ",
                    "assessment": "wrong",
                    "comment": "应为 r dr dθ。",
                },
            ],
            "mistakes": [
                {
                    "tag": "漏乘雅可比因子",
                    "knowledge_point": "积分领地",
                    "detail": "面积元素漏了 r。",
                    "confidence": "high",
                }
            ],
            "next_step": "在交互研习中复练面积元素。",
            "raw_fallback": "",
        }

    def weekly_hint(self, user_id, **kwargs):
        self.calls.append((user_id, "weekly_hint", kwargs))
        return {
            "title": "再看面积元素",
            "hint": "先想想极坐标小块为什么随 r 变宽。",
            "next_question": "雅可比行列式的绝对值是多少？",
            "verification_status": "AI_GENERATED",
            "provider_source": "official",
            "model": "deepseek-chat",
            "latency_ms": 25,
            "task_id": 500,
            "evidence": kwargs["evidence"],
        }

    def generate_weekly_review(self, user_id, **kwargs):
        self.calls.append((user_id, "generate_weekly_review", kwargs))
        return {
            "review": self.review_data,
            "task": {
                "id": 501,
                "provider_source": "official",
                "model": "deepseek-chat",
                "verification_status": "AI_GENERATED",
                "latency_ms": 25,
                "evidence": kwargs["evidence"],
                "created_at": None,
            },
        }

    def get_latest_weekly_review(self, user_id, submission_id):
        return self.latest


class FakeArchive:
    def __init__(self):
        self.saved = []
        self.rows = []

    def save_mistakes(self, user_id, **kwargs):
        self.saved.append((user_id, kwargs))
        rows = []
        for index, item in enumerate(kwargs["items"]):
            row = {
                "id": 40 + index,
                "user_id": user_id,
                "title": kwargs["title"],
                "error_tag": item["tag"],
                "error_detail": item["detail"],
                "knowledge_point": item["knowledge_point"],
                "knowledge_point_id": 3,
                "confidence": item["confidence"],
                "confirmation_status": "pending",
                "occurrence_count": 1,
                "source_scene": kwargs["source_scene"],
                "source_type": kwargs["source_type"],
                "source_id": kwargs["source_id"],
                "verification_status": "AI_GENERATED",
                "created_at": datetime(2026, 12, 23, 12, 0),
                "updated_at": datetime(2026, 12, 23, 12, 0),
                "last_seen_at": datetime(2026, 12, 23, 12, 0),
            }
            self.rows.append(row)
            rows.append(row)
        return rows

    def list_mistakes(self, user_id, knowledge_point_id=None, limit=50):
        return list(self.rows)

    def list_knowledge_points(self):
        return [{"id": 3, "name": "积分领地"}]


class FakeContent:
    def list_knowledge_points(self):
        return [{"id": 3, "name": "积分领地"}]


def test_parse_json_object_handles_plain_fenced_and_rejects_prose_json():
    assert parse_json_object('{"a": 1}') == {"a": 1}
    assert parse_json_object('```json\n{"message": "先想一想"}\n```') == {"message": "先想一想"}
    with pytest.raises(ApiError) as exc:
        parse_json_object("not json at all")
    assert exc.value.status_code == 502


def test_run_task_parses_json_records_audit_and_marks_unverified(monkeypatch):
    tasks = []
    monkeypatch.setattr(ai_repo, "get_user_ai_setting", lambda conn, user_id: None)

    def fake_insert(conn, *args):
        tasks.append(args)
        return 77

    monkeypatch.setattr(ai_repo, "insert_ai_task", fake_insert)
    settings = replace(
        Settings(),
        token_secret="unit-secret",
        ai_official_api_key="sk-test-key",
        ai_official_model="deepseek-chat",
        ai_official_base_url="https://api.example.com/v1",
    )
    client = FakeClient('```json\n{"message": "先写出已知条件"}\n```')
    service = SuperMathAiService(FakeDb(), settings, client=client)
    evidence = [{"type": "personal_mistake", "id": 9, "title": "漏乘 r"}]
    result = service.run_task(
        7,
        scene="interactive_study",
        task_type="guide",
        source_type="study_session",
        source_id=12,
        system_prompt="只输出 JSON",
        user_prompt="请引导我",
        evidence=evidence,
    )
    assert result["data"] == {"message": "先写出已知条件"}
    assert result["task_id"] == 77 and result["verification_status"] == "AI_GENERATED"
    assert result["evidence"] == evidence and result["provider_source"] == "official"
    assert len(tasks) == 1
    args = tasks[0]
    assert args[0:6] == (7, "interactive_study", "guide", "study_session", 12, "official")
    assert args[6] == "deepseek-chat" and args[8] == "succeeded" and args[9] == "AI_GENERATED"
    assert (
        args[11] == result["content"] and args[12] == {"message": "先写出已知条件"} and args[13] == evidence
    )
    assert client.calls[0][1][0] == {"role": "system", "content": "只输出 JSON"}


def test_run_task_invalid_json_records_failed_audit_and_returns_502(monkeypatch):
    tasks = []
    monkeypatch.setattr(ai_repo, "get_user_ai_setting", lambda conn, user_id: None)
    monkeypatch.setattr(ai_repo, "insert_ai_task", lambda conn, *args: tasks.append(args) or 78)
    settings = replace(
        Settings(),
        token_secret="unit-secret",
        ai_official_api_key="sk-test-key",
        ai_official_model="deepseek-chat",
        ai_official_base_url="https://api.example.com/v1",
    )
    service = SuperMathAiService(FakeDb(), settings, client=FakeClient("not a JSON object"))
    with pytest.raises(ApiError) as exc:
        service.run_task(
            7, scene="weekly_practice", task_type="review", system_prompt="JSON only", user_prompt="review"
        )
    assert exc.value.status_code == 502
    assert tasks[0][8] == "failed" and "格式异常" in tasks[0][14]


def test_weekly_hint_is_limited_to_active_question_and_never_promises_final_answer(monkeypatch):
    now = datetime(2026, 12, 23, 12, 0)
    question = {
        "id": 5,
        "title": "极坐标换元",
        "content": "计算单位圆盘上的二重积分",
        "deadline": now + timedelta(hours=2),
        "status": "published",
    }
    monkeypatch.setattr(weekly_repo, "get_question_by_id", lambda conn, qid: dict(question))
    ai = FakeAi()
    service = WeeklyPracticeService(FakeDb(), now=lambda: now, ai=ai)
    result = service.request_hint(7, {"question_id": 5, "current_step": "我把 x 换成了 r cosθ"})
    assert (
        result["question_id"] == 5
        and result["task_id"] == 500
        and result["verification_status"] == "AI_GENERATED"
    )
    assert result["hint"] and result["next_question"]
    user_id, method, kwargs = ai.calls[0]
    assert user_id == 7 and method == "weekly_hint"
    assert kwargs["question_id"] == 5 and kwargs["question_title"] == "极坐标换元"
    assert "单位圆盘" in kwargs["question_content"] and "r cosθ" in kwargs["current_step"]
    system_prompt, user_prompt = tasks.weekly_hint_messages(
        {"title": kwargs["question_title"], "content": kwargs["question_content"]}, kwargs["current_step"]
    )
    assert "严禁直接给出最终答案" in system_prompt
    assert "当前题目" not in user_prompt and "极坐标换元" in user_prompt
    question["deadline"] = now - timedelta(seconds=1)
    with pytest.raises(ValueError, match="已超过截止时间"):
        service.request_hint(7, {"question_id": 5})


def test_weekly_review_requires_typed_steps_and_archives_ai_mistakes(monkeypatch):
    row = {
        "id": 81,
        "question_id": 5,
        "student_id": 7,
        "answer_image_urls": [],
        "answer_text": "面积元素写成 dr dθ，积分得到 2π/3。",
        "submit_time": datetime(2026, 12, 23, 12, 0),
        "score": None,
        "teacher_comment": None,
        "status": "submitted",
        "question_title": "极坐标换元",
        "question_content": "计算单位圆盘上的二重积分",
        "question_max_score": Decimal("10.00"),
    }
    monkeypatch.setattr(weekly_repo, "get_student_submission_with_question", lambda conn, sid, uid: dict(row))
    ai = FakeAi()
    archive = FakeArchive()
    service = WeeklyPracticeService(FakeDb(), ai=ai, archive=archive, content=FakeContent())
    result = service.generate_submission_review(7, 81)
    assert result["submission_id"] == 81 and result["task"]["id"] == 501
    assert result["review"]["steps"][1]["assessment"] == "wrong"
    assert result["task"]["verification_status"] == "AI_GENERATED"
    assert len(result["mistakes"]) == 1 and result["mistakes"][0]["error_tag"] == "漏乘雅可比因子"
    assert len(archive.saved) == 1
    user_id, saved = archive.saved[0]
    assert (
        user_id == 7
        and saved["source_scene"] == "weekly_practice"
        and saved["source_type"] == "weekly_submission"
    )
    assert saved["source_id"] == 81 and saved["ai_task_id"] == 501
    assert saved["items"][0]["confidence"] == "high"
    _user_id, method, kwargs = ai.calls[0]
    assert method == "generate_weekly_review" and kwargs["submission_id"] == 81
    assert kwargs["graded"] is False and kwargs["knowledge_points"] == ["积分领地"]
    _system, user_prompt = tasks.weekly_review_messages(
        question_title=kwargs["question_title"],
        question_content=kwargs["question_content"],
        answer_text=kwargs["answer_text"],
        knowledge_points=kwargs["knowledge_points"],
        graded=kwargs["graded"],
        score=kwargs["score"],
        max_score=kwargs["max_score"],
        teacher_comment=kwargs["teacher_comment"],
    )
    assert "教师尚未批改" in user_prompt
    assert "当前未接入 OCR" not in user_prompt and "可选知识点词表：积分领地" in user_prompt
    row["answer_text"] = ""
    with pytest.raises(ValueError, match="未接入 OCR"):
        service.generate_submission_review(7, 81)
