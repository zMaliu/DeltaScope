from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock

from app.core.security.tokens import TokenService
from pymysql import OperationalError


def _headers(token_service: TokenService, user_id: int = 1, role: str = "student"):
    token = token_service.create_token({"user_id": user_id, "role": role})
    return {"Authorization": "Bearer " + token}


def test_register_login_routes_return_explicit_contract(container, client, monkeypatch):
    auth_payload = {
        "user_id": 1,
        "phone": "13900000002",
        "nickname": "演示用户",
        "role": "student",
        "token": "t",
    }
    seen = {}

    def fake_register(payload):
        seen["register"] = payload
        return auth_payload

    monkeypatch.setattr(container.identity_access, "register_user", fake_register)
    monkeypatch.setattr(container.identity_access, "login_user", lambda payload: auth_payload)
    register_resp = client.post(
        "/api/identity-access/auth/register",
        json={"phone": "13900000002", "password": "devtest123", "role": "student"},
    )
    login_resp = client.post(
        "/api/identity-access/auth/login", json={"account": "13900000002", "password": "devtest123"}
    )
    assert register_resp.status_code == 200
    assert register_resp.json == {"code": 0, "data": auth_payload}
    assert seen["register"]["role"] == "student"
    assert login_resp.status_code == 200
    assert login_resp.json["data"]["token"] == "t"


def test_student_routes_require_token_and_role(container, client, token_service, monkeypatch):
    question = {
        "id": 99,
        "teacher_id": 3,
        "title": "题目",
        "content": "内容",
        "image_urls": ["/uploads/a.jpg"],
        "max_score": Decimal("10.00"),
        "deadline": datetime(2026, 12, 31, 23, 59),
        "status": "published",
    }
    monkeypatch.setattr(container.weekly_practice, "get_current_question", lambda: question)

    assert client.get("/api/weekly-practice/student/question/current").status_code == 401
    response = client.get("/api/weekly-practice/student/question/current", headers=_headers(token_service))
    assert response.status_code == 200
    assert response.json["data"]["title"] == "题目"
    assert response.json["data"]["max_score"] == "10.00"
    assert (
        client.get(
            "/api/weekly-practice/student/question/current", headers=_headers(token_service, role="teacher")
        ).status_code
        == 403
    )


def test_identity_headers_are_not_trusted(client):
    response = client.get(
        "/api/weekly-practice/student/question/current", headers={"X-User-Id": "1", "X-User-Role": "student"}
    )
    assert response.status_code == 401
    assert response.json == {"code": 401, "message": "未登录"}


def test_student_learning_module_routes_return_data_envelopes(container, client, token_service, monkeypatch):
    headers = _headers(token_service)
    monkeypatch.setattr(
        container.learning_content, "fetch_resource_center", lambda category: {"filters": [], "resources": []}
    )
    monkeypatch.setattr(
        container.knowledge_commons,
        "fetch_forum_home",
        lambda channel: {"channels": [], "posts": []},
    )
    monkeypatch.setattr(
        container.learning_content, "fetch_knowledge_graph", lambda course: {"nodes": [], "rules": []}
    )
    monkeypatch.setattr(
        container.learning_insights,
        "get_dashboard",
        lambda user_id: {
            "dimensions": [],
            "suggestions": [],
            "stats": {"submitted": 0, "graded": 0, "forum_posts": 0, "resource_views": 0},
        },
    )

    for path in [
        "/api/learning-content/resources",
        "/api/knowledge-commons/forum",
        "/api/learning-content/knowledge-graph",
        "/api/learning-archive/dashboard",
    ]:
        response = client.get(path, headers=headers)
        assert response.status_code == 200, path
        assert response.json["code"] == 0
        assert isinstance(response.json["data"], dict)


def test_forum_post_route_validates_payload_before_service(container, client, token_service, monkeypatch):
    calls = []
    monkeypatch.setattr(
        container.knowledge_commons,
        "publish_forum_post",
        lambda user_id, payload: calls.append((user_id, payload)) or {"post_id": 9},
    )
    invalid = client.post(
        "/api/knowledge-commons/forum/post",
        json={"title": "短", "content": "也短", "channel": "qa"},
        headers=_headers(token_service),
    )
    assert invalid.status_code == 400
    assert invalid.json["code"] == 400 and calls == []
    response = client.post(
        "/api/knowledge-commons/forum/post",
        json={"title": "极限定义问题", "content": "这里为什么需要取有限覆盖？", "channel": "qa"},
        headers=_headers(token_service),
    )
    assert response.status_code == 200
    assert response.json == {"code": 0, "data": {"post_id": 9}}
    assert calls[0][0] == 1


def test_teacher_grade_contract_returns_string_score(container, client, token_service, monkeypatch):
    monkeypatch.setattr(
        container.weekly_practice,
        "grade_student_answer",
        lambda payload: {"submission_id": payload["submission_id"], "score": "7"},
    )
    response = client.post(
        "/api/weekly-practice/teacher/submission/grade",
        json={"submission_id": 5, "score": 7, "teacher_comment": "不错"},
        headers=_headers(token_service, user_id=2, role="teacher"),
    )
    assert response.status_code == 200
    assert response.json == {"code": 0, "data": {"submission_id": 5, "score": "7"}}


def test_malformed_json_has_a_stable_client_error(client):
    response = client.post(
        "/api/identity-access/auth/login", data="{invalid", content_type="application/json"
    )
    assert response.status_code == 400
    assert response.json["code"] == 400
    assert response.headers.get("X-Request-ID")


def test_unexpected_errors_do_not_leak_exception_text(container, client, token_service, monkeypatch):
    def boom():
        raise RuntimeError("database password leaked")

    monkeypatch.setattr(container.weekly_practice, "get_current_question", boom)
    response = client.get("/api/weekly-practice/student/question/current", headers=_headers(token_service))
    assert response.status_code == 500
    assert response.json["message"] == "服务器内部错误"
    assert "database password leaked" not in response.get_data(as_text=True)
    assert response.headers["X-Request-ID"] == response.json["request_id"]


def test_liveness_and_readiness_checks(container, client, monkeypatch):
    assert client.get("/health/live").json == {"status": "ok"}
    fake_connection = MagicMock()
    monkeypatch.setattr(container.db, "connection", lambda: fake_connection)
    assert client.get("/health/ready").status_code == 200
    assert client.get("/health/ready").json == {"status": "ok"}

    def broken():
        raise OperationalError("connection refused")

    monkeypatch.setattr(container.db, "connection", broken)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json["status"] == "unavailable"


def test_unknown_route_uses_json_error_envelope(client):
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json == {"code": 404, "message": "Not Found"}


def test_registration_validation_runs_before_service(container, client, monkeypatch):
    def fail(payload):
        raise AssertionError("service must not be called")

    monkeypatch.setattr(container.identity_access, "register_user", fail)
    response = client.post(
        "/api/identity-access/auth/register", json={"phone": "13900000003", "password": "short"}
    )
    assert response.status_code == 400
    assert response.json["message"] == "请求数据无效"


def test_select_role_requires_authentication(client, monkeypatch):
    response = client.post(
        "/api/identity-access/auth/select-role", json={"target_role": "teacher", "teacher_auth_code": "x"}
    )
    assert response.status_code == 401
    response = client.post(
        "/api/identity-access/auth/select-role",
        json={"target_role": "teacher", "teacher_auth_code": "x"},
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code == 401


def test_question_dto_serializes_datetime_and_decimal(container, client, token_service, monkeypatch):
    question = {
        "id": 1,
        "teacher_id": 2,
        "title": "t",
        "content": "c",
        "image_urls": [],
        "max_score": Decimal("10.50"),
        "deadline": datetime(2026, 1, 1, 12, 0),
        "status": "published",
    }
    monkeypatch.setattr(container.weekly_practice, "get_current_question", lambda: question)
    response = client.get("/api/weekly-practice/student/question/current", headers=_headers(token_service))
    assert response.json["data"]["max_score"] == "10.50"
    assert response.json["data"]["deadline"].endswith("GMT")


def test_ai_provider_status_and_test_routes(container, client, token_service, monkeypatch):
    status_payload = {
        "effective_source": "official",
        "user_configured": False,
        "user_enabled": False,
        "official_available": True,
        "official_model": "official-model",
    }
    monkeypatch.setattr(container.supermath_ai, "get_provider_status", lambda user_id: status_payload)
    monkeypatch.setattr(
        container.supermath_ai,
        "test_provider",
        lambda user_id: {
            "ok": True,
            "provider_source": "official",
            "model": "official-model",
            "latency_ms": 12,
            "reply_preview": "OK",
        },
    )
    assert client.get("/api/supermath-ai/provider").status_code == 401
    response = client.get("/api/supermath-ai/provider", headers=_headers(token_service, role="teacher"))
    assert response.status_code == 200
    assert response.json["data"]["effective_source"] == "official"
    tested = client.post("/api/supermath-ai/provider/test", headers=_headers(token_service))
    assert tested.status_code == 200
    assert tested.json["data"] == {
        "ok": True,
        "provider_source": "official",
        "model": "official-model",
        "latency_ms": 12,
        "reply_preview": "OK",
    }


def test_ai_provider_save_and_delete_routes_never_echo_api_key(container, client, token_service, monkeypatch):
    captured = {}
    saved_status = {
        "effective_source": "user",
        "user_configured": True,
        "user_enabled": True,
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "api_key_masked": "••••5678",
        "official_available": False,
    }

    def fake_save(user_id, payload):
        captured["user_id"] = user_id
        captured["payload"] = payload
        return saved_status

    monkeypatch.setattr(container.supermath_ai, "save_user_provider", fake_save)
    monkeypatch.setattr(
        container.supermath_ai,
        "delete_user_provider",
        lambda user_id: {
            "effective_source": "none",
            "user_configured": False,
            "user_enabled": False,
            "official_available": False,
        },
    )
    headers = _headers(token_service, user_id=7)
    invalid = client.put(
        "/api/supermath-ai/provider",
        json={"base_url": "https://api.deepseek.com/v1", "api_key": "sk-secret-12345678", "model": ""},
        headers=headers,
    )
    assert invalid.status_code == 400
    response = client.put(
        "/api/supermath-ai/provider",
        json={
            "base_url": "https://api.deepseek.com/v1",
            "api_key": "sk-secret-12345678",
            "model": "deepseek-chat",
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json["data"]["effective_source"] == "user"
    assert "sk-secret-12345678" not in response.get_data(as_text=True)
    assert captured["user_id"] == 7 and captured["payload"]["model"] == "deepseek-chat"
    deleted = client.delete("/api/supermath-ai/provider", headers=headers)
    assert deleted.status_code == 200 and deleted.json["data"]["effective_source"] == "none"


def test_supermath_ai_chat_route_validates_and_returns_generated_status(
    container, client, token_service, monkeypatch
):
    monkeypatch.setattr(
        container.supermath_ai,
        "chat",
        lambda user_id, payload: {
            "content": "候选讲解",
            "provider_source": "user",
            "model": "deepseek-chat",
            "verification_status": "AI_GENERATED",
            "evidence": [],
            "latency_ms": 20,
        },
    )
    headers = _headers(token_service)
    assert client.post("/api/supermath-ai/chat", json={"prompt": "x"}).status_code == 401
    blank = client.post("/api/supermath-ai/chat", json={"prompt": "   "}, headers=headers)
    assert blank.status_code == 400
    response = client.post("/api/supermath-ai/chat", json={"prompt": "解释极限定义"}, headers=headers)
    assert response.status_code == 200
    assert response.json["data"]["verification_status"] == "AI_GENERATED"
    assert response.json["data"]["content"] == "候选讲解"


def test_interactive_study_routes_validate_and_return_contract(container, client, token_service, monkeypatch):
    headers = _headers(token_service)
    assert client.post("/api/interactive-study/sessions", json={"knowledge_point_id": 3}).status_code == 401
    invalid = client.post("/api/interactive-study/sessions", json={}, headers=headers)
    assert invalid.status_code == 400
    monkeypatch.setattr(
        container.interactive_study,
        "create_session",
        lambda user_id, payload: {
            "session_id": 12,
            "phase": "understand",
            "topic": "积分领地",
            "opening": {"message": "先说说你的理解", "verification_status": "AI_GENERATED"},
        },
    )
    monkeypatch.setattr(
        container.interactive_study,
        "get_session",
        lambda user_id, session_id: {
            "session_id": session_id,
            "knowledge_point_id": 3,
            "topic": "积分领地",
            "phase": "understand",
            "status": "active",
            "steps": [{"id": 1, "role": "ai", "content": "先说说你的理解"}],
        },
    )
    monkeypatch.setattr(
        container.interactive_study,
        "submit_step",
        lambda user_id, session_id, payload: {
            "session_id": session_id,
            "phase": "solve",
            "feedback": "这一步的面积元素漏了因子 r",
            "verification_status": "AI_GENERATED",
            "next_action": "advance",
            "evidence": [{"type": "personal_mistake", "id": 1, "title": "漏乘 r"}],
        },
    )
    monkeypatch.setattr(
        container.interactive_study,
        "finish_session",
        lambda user_id, session_id, payload: {"session_id": session_id, "status": "completed"},
    )
    created = client.post("/api/interactive-study/sessions", json={"knowledge_point_id": 3}, headers=headers)
    assert created.status_code == 200
    assert created.json["data"]["session_id"] == 12 and created.json["data"]["topic"] == "积分领地"
    fetched = client.get("/api/interactive-study/sessions/12", headers=headers)
    assert fetched.status_code == 200 and fetched.json["data"]["steps"][0]["content"] == "先说说你的理解"
    invalid_step = client.post("/api/interactive-study/sessions/12/steps", json={}, headers=headers)
    assert invalid_step.status_code == 400
    step = client.post(
        "/api/interactive-study/sessions/12/steps", json={"content": "令 x = r cos θ"}, headers=headers
    )
    assert step.status_code == 200 and step.json["data"]["phase"] == "solve"
    finished = client.post(
        "/api/interactive-study/sessions/12/finish", json={"confirm": True}, headers=headers
    )
    assert finished.status_code == 200 and finished.json["data"]["status"] == "completed"


def test_supermath_ai_overview_route_is_authenticated(container, client, token_service, monkeypatch):
    assert client.get("/api/supermath-ai/overview").status_code == 401
    monkeypatch.setattr(
        container.learning_hub,
        "overview",
        lambda user_id: {
            "provider": {"effective_source": "official"},
            "weekly": {"question": None, "submission": None},
            "mistakes": [],
            "sessions": [],
            "cards": [],
            "stats": {
                "mistakes_total": 0,
                "mistakes_pending": 0,
                "repeated_mistakes": 0,
                "sessions_completed": 0,
                "cards_published": 0,
            },
        },
    )
    response = client.get("/api/supermath-ai/overview", headers=_headers(token_service))
    assert response.status_code == 200
    assert response.json["data"]["provider"]["effective_source"] == "official"
