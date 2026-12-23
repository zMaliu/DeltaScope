import io
import os
import random
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from app import create_app
from app.container import Container
from app.core.config import Settings
from app.core.security.tokens import TokenService
from manage import migrate

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="set RUN_DB_TESTS=1 with a running MySQL instance for integration tests",
)


def _phone() -> str:
    return "139" + "".join(str(random.randint(0, 9)) for _ in range(8))


@pytest.fixture(scope="module")
def integration(tmp_path_factory):
    base = Settings.from_env()
    settings = replace(
        base,
        app_env="development",
        token_secret="integration-test-token-secret-0123456789",
        admin_account="admin",
        admin_password="admin12345",
        admin_nickname="系统管理员",
        teacher_auth_code="gdutmath",
        uploads_dir=str(tmp_path_factory.mktemp("uploads")),
    )
    migrate(settings)
    migrate(settings)
    container = Container(settings)
    admin_id = container.identity_access.bootstrap_admin()
    assert admin_id > 0
    assert container.identity_access.bootstrap_admin() == admin_id
    app = create_app(settings, container)
    app.config.update(TESTING=True)
    return app, settings


def _data(response):
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    assert payload["code"] == 0
    return payload["data"]


def _auth(token: str):
    return {"Authorization": "Bearer " + token}


def test_full_business_flow(integration):
    app, settings = integration
    client = app.test_client()

    admin = _data(
        client.post("/api/identity-access/auth/login", json={"account": "admin", "password": "admin12345"})
    )
    assert admin["role"] == "admin"
    admin_headers = _auth(admin["token"])

    first_phone = _phone()
    student = _data(
        client.post(
            "/api/identity-access/auth/register",
            json={"phone": first_phone, "password": "strong-pass-1", "role": "student"},
        )
    )
    assert student["role"] == "student"
    duplicate = client.post(
        "/api/identity-access/auth/register",
        json={"phone": first_phone, "password": "strong-pass-1", "role": "student"},
    )
    assert duplicate.status_code == 409 and duplicate.json["code"] == 409
    login = _data(
        client.post(
            "/api/identity-access/auth/login", json={"account": first_phone, "password": "strong-pass-1"}
        )
    )
    assert login["role"] == "student" and login["token"]

    assert (
        client.get(
            "/api/weekly-practice/student/question/current", headers=_auth(student["token"])
        ).status_code
        == 200
    )
    certified = _data(
        client.post(
            "/api/identity-access/auth/select-role",
            json={"target_role": "teacher", "teacher_auth_code": "gdutmath"},
            headers=_auth(student["token"]),
        )
    )
    assert certified["role"] == "teacher"
    teacher_headers = _auth(certified["token"])

    now = datetime.now()
    deadline = (now + timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
    published = _data(
        client.post(
            "/api/weekly-practice/teacher/question/publish",
            json={
                "title": "极限证明",
                "content": "请证明极限存在",
                "image_urls": ["/uploads/question.jpg"],
                "max_score": 10,
                "deadline": deadline,
            },
            headers=teacher_headers,
        )
    )
    question_id = published["question_id"]

    second_phone = _phone()
    second = _data(
        client.post(
            "/api/identity-access/auth/register",
            json={"phone": second_phone, "password": "strong-pass-2"},
        )
    )
    student_headers = _auth(second["token"])
    current = _data(client.get("/api/weekly-practice/student/question/current", headers=student_headers))
    assert current["id"] == question_id and current["image_urls"] == ["/uploads/question.jpg"]

    submitted = _data(
        client.post(
            "/api/weekly-practice/student/answer/submit",
            json={"question_id": question_id, "image_urls": ["/uploads/answer.jpg"]},
            headers=student_headers,
        )
    )
    submission_id = submitted["submission_id"]
    duplicate_submit = client.post(
        "/api/weekly-practice/student/answer/submit",
        json={"question_id": question_id, "image_urls": ["/uploads/answer.jpg"]},
        headers=student_headers,
    )
    assert duplicate_submit.status_code == 400
    result = _data(
        client.get(
            f"/api/weekly-practice/student/answer/result?question_id={question_id}", headers=student_headers
        )
    )
    assert result["status"] == "submitted" and result["answer_image_urls"] == ["/uploads/answer.jpg"]

    pending = _data(client.get("/api/weekly-practice/teacher/submissions/pending", headers=teacher_headers))
    assert [item["id"] for item in pending] == [submission_id]
    detail = _data(
        client.get(
            f"/api/weekly-practice/teacher/submission/detail?submission_id={submission_id}",
            headers=teacher_headers,
        )
    )
    assert detail["student_id"] == second["user_id"]

    first_grade = _data(
        client.post(
            "/api/weekly-practice/teacher/submission/grade",
            json={"submission_id": submission_id, "score": 8, "teacher_comment": "思路清晰"},
            headers=teacher_headers,
        )
    )
    assert first_grade == {"submission_id": submission_id, "score": "8"}
    regrade = _data(
        client.post(
            "/api/weekly-practice/teacher/submission/grade",
            json={"submission_id": submission_id, "score": 6.5, "teacher_comment": "补充步骤"},
            headers=teacher_headers,
        )
    )
    assert regrade["score"] == "6.5"
    graded = _data(
        client.get(
            f"/api/weekly-practice/student/answer/result?question_id={question_id}", headers=student_headers
        )
    )
    assert (
        graded["status"] == "graded" and graded["score"] == "6.50" and graded["teacher_comment"] == "补充步骤"
    )
    assert (
        _data(client.get("/api/weekly-practice/teacher/submissions/pending", headers=teacher_headers)) == []
    )

    ranking = _data(client.get("/api/learning-archive/ranking?limit=100"))
    row = next(item for item in ranking if item["user_id"] == second["user_id"])
    assert row["total_score"] == "6.50"
    assert row["nickname"] == "未设置昵称"

    profile = _data(
        client.post(
            "/api/identity-access/profile/update",
            json={
                "real_name": "李同学",
                "college": "数学与统计学院",
                "nickname": "小李",
                "major": "数学分析",
                "school": "广东工业大学",
                "grade": "2026",
                "class_name": "1班",
                "avatar_url": "",
            },
            headers=student_headers,
        )
    )
    assert profile["real_name"] == "李同学" and profile["nickname"] == "小李"
    assert (
        _data(client.get("/api/identity-access/profile/me", headers=student_headers))["phone"] == second_phone
    )

    post = _data(
        client.post(
            "/api/knowledge-commons/forum/post",
            json={
                "title": "极限证明求助",
                "content": "这里的有限覆盖如何应用？",
                "channel": "qa",
                "course": "数学分析",
            },
            headers=student_headers,
        )
    )
    forum = _data(client.get("/api/knowledge-commons/forum?channel=qa", headers=student_headers))
    assert any(
        item["id"] == post["post_id"] and item["author_id"] == second["user_id"] for item in forum["posts"]
    )
    post_detail = _data(
        client.get(f"/api/knowledge-commons/forum/post/{post['post_id']}", headers=student_headers)
    )
    assert post_detail["title"] == "极限证明求助"

    dashboard = _data(client.get("/api/learning-archive/dashboard", headers=student_headers))
    assert dashboard["stats"] == {"submitted": 1, "graded": 1, "forum_posts": 1, "resource_views": 0}
    assert dashboard["dimensions"][0]["value"] == "1 次提交"

    resources = _data(client.get("/api/learning-content/resources", headers=student_headers))
    assert len(resources["resources"]) >= 3 and resources["filters"][0]["label"] == "全部"
    resource_detail = _data(
        client.get(
            f"/api/learning-content/resources/{resources['resources'][0]['id']}", headers=student_headers
        )
    )
    assert resource_detail["summary"]
    graph = _data(
        client.get("/api/learning-content/knowledge-graph?course=数学分析", headers=student_headers)
    )
    assert len(graph["nodes"]) >= 4 and graph["rules"]

    search = _data(
        client.get(f"/api/identity-access/admin/users/search?keyword={second_phone}", headers=admin_headers)
    )
    assert [item["account"] for item in search] == [second_phone]
    granted = _data(
        client.post(
            "/api/identity-access/admin/role/teacher/grant",
            json={"account": second_phone},
            headers=admin_headers,
        )
    )
    assert granted == {"account": second_phone, "role": "teacher"}
    revoked = _data(
        client.post(
            "/api/identity-access/admin/role/teacher/revoke",
            json={"account": second_phone},
            headers=admin_headers,
        )
    )
    assert revoked == {"account": second_phone, "role": "student"}

    upload = client.post(
        "/api/media-upload/upload",
        data={"file": (io.BytesIO(b"image-content"), "answer.png")},
        content_type="multipart/form-data",
        headers=student_headers,
    )
    url = _data(upload)["url"]
    assert client.get(url).data == b"image-content"

    token = TokenService.from_settings(settings).create_token({"user_id": 1, "role": "admin"})
    assert token
    assert Path(settings.uploads_dir).exists()


def test_ai_provider_settings_flow(integration):
    app, settings = integration
    client = app.test_client()
    student = _data(
        client.post(
            "/api/identity-access/auth/register",
            json={"phone": _phone(), "password": "strong-pass-ai", "role": "student"},
        )
    )
    headers = _auth(student["token"])
    fallback = "official" if (settings.ai_official_api_key and settings.ai_official_model) else "none"
    initial = _data(client.get("/api/supermath-ai/provider", headers=headers))
    assert initial["effective_source"] == fallback and initial["user_configured"] is False
    saved = _data(
        client.put(
            "/api/supermath-ai/provider",
            json={
                "base_url": "https://api.deepseek.com/v1/",
                "api_key": "sk-integration-12345678",
                "model": "deepseek-chat",
                "enabled": True,
            },
            headers=headers,
        )
    )
    assert saved["effective_source"] == "user" and saved["user_configured"] is True
    assert saved["base_url"] == "https://api.deepseek.com/v1" and saved["api_key_masked"] == "••••5678"
    assert "sk-integration-12345678" not in str(saved)
    updated = _data(
        client.put(
            "/api/supermath-ai/provider",
            json={
                "base_url": "https://api.deepseek.com/v1",
                "api_key": "",
                "model": "deepseek-reasoner",
                "enabled": True,
            },
            headers=headers,
        )
    )
    assert updated["model"] == "deepseek-reasoner" and updated["api_key_masked"] == "••••5678"
    disabled = _data(
        client.put(
            "/api/supermath-ai/provider",
            json={
                "base_url": "https://api.deepseek.com/v1",
                "api_key": "",
                "model": "deepseek-reasoner",
                "enabled": False,
            },
            headers=headers,
        )
    )
    assert disabled["effective_source"] == fallback and disabled["user_enabled"] is False
    deleted = _data(client.delete("/api/supermath-ai/provider", headers=headers))
    assert deleted["user_configured"] is False and deleted["effective_source"] == fallback
