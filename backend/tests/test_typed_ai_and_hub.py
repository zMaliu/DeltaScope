from contextlib import contextmanager
from dataclasses import replace

from app.core.config import Settings
from app.modules.supermath_ai import repository as ai_repo
from app.modules.supermath_ai.service import SuperMathAiService
from app.read_models.learning_hub import LearningHubService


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
        return self.content, 12


def _service(monkeypatch, content):
    monkeypatch.setattr(ai_repo, "get_user_ai_setting", lambda conn, user_id: None)
    next_id = {"value": 500}

    def fake_insert(conn, *args):
        next_id["value"] += 1
        return next_id["value"]

    monkeypatch.setattr(ai_repo, "insert_ai_task", fake_insert)
    settings = replace(
        Settings(),
        token_secret="unit-secret",
        ai_official_api_key="sk-test",
        ai_official_model="deepseek-chat",
        ai_official_base_url="https://api.example.com/v1",
    )
    return SuperMathAiService(FakeDb(), settings, client=FakeClient(content))


def test_typed_weekly_hint_returns_normalized_fields_and_audit(monkeypatch):
    service = _service(
        monkeypatch,
        '{"title":"再看一步","hint":"先判断换元后的范围。","next_question":"r 的范围是什么？"}',
    )
    evidence = [{"type": "weekly_question", "id": 5, "title": "极坐标"}]
    result = service.weekly_hint(
        7,
        question_id=5,
        question_title="极坐标",
        question_content="计算二重积分",
        current_step="我把 x 换成了 r cosθ",
        evidence=evidence,
    )
    assert result["title"] == "再看一步" and result["hint"].startswith("先判断")
    assert result["next_question"].startswith("r 的范围")
    assert result["task_id"] == 501 and result["evidence"] == evidence
    assert result["verification_status"] == "AI_GENERATED"


def test_typed_weekly_review_normalizes_steps_mistakes_and_task(monkeypatch):
    service = _service(
        monkeypatch,
        '{"summary":"整体正确","steps":[{"step":"换元","assessment":"correct","comment":"ok"}],'
        '"mistakes":[{"tag":"漏乘 r","knowledge_point":"积分","detail":"面积元漏 r","confidence":"high"}],'
        '"next_step":"再练面积元"}',
    )
    result = service.generate_weekly_review(
        7,
        submission_id=81,
        question_title="极坐标",
        question_content="计算二重积分",
        answer_text="dr dtheta",
        knowledge_points=["积分"],
        graded=False,
        evidence=[{"type": "weekly_submission", "id": 81}],
    )
    assert result["task"]["id"] == 501 and result["task"]["verification_status"] == "AI_GENERATED"
    assert result["review"]["summary"] == "整体正确"
    assert result["review"]["mistakes"][0]["confidence"] == "high"
    assert result["review"]["steps"][0]["assessment"] == "correct"


class FakeHubAi:
    def get_provider_status(self, user_id):
        return {
            "effective_source": "official",
            "official_available": True,
            "official_model": "deepseek-chat",
            "model": "deepseek-chat",
            "user_configured": False,
            "policy": "user_first_then_official",
        }


class FakeHubArchive:
    def get_overview_snapshot(self, user_id):
        return {"mistakes": [{"id": 1}], "stats": {"total": 2, "pending": 1, "repeated": 1}}


class FakeHubWeekly:
    def get_weekly_snapshot(self, user_id):
        return {"question": {"id": 5}, "submission": None}


class FakeHubInteractive:
    def get_overview_snapshot(self, user_id, limit=3):
        return {"sessions": [{"id": 9}], "stats": {"completed": 3}}


class FakeHubKnowledge:
    def get_public_cards_overview(self, limit=3):
        return {"cards": [{"id": 4}], "total": 6}


def test_learning_hub_composes_read_model_from_public_contracts_only():
    hub = LearningHubService(
        FakeHubAi(), FakeHubArchive(), FakeHubWeekly(), FakeHubInteractive(), FakeHubKnowledge()
    )
    data = hub.overview(7)
    assert data["provider"]["effective_source"] == "official"
    assert data["mistakes"] == [{"id": 1}] and data["cards"] == [{"id": 4}]
    assert data["weekly"] == {"question": {"id": 5}, "submission": None}
    assert data["stats"] == {
        "mistakes_total": 2,
        "mistakes_pending": 1,
        "repeated_mistakes": 1,
        "sessions_completed": 3,
        "cards_published": 6,
    }
