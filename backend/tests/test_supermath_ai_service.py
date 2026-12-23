from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime

import pytest
from app.core.errors import ApiError
from app.modules.supermath_ai import repository as ai_repo
from app.modules.supermath_ai.client import UpstreamError, UpstreamTimeoutError
from app.modules.supermath_ai.service import SuperMathAiService


class FakeDb:
    @contextmanager
    def connection(self):
        yield object()

    @contextmanager
    def transaction(self):
        yield object()


class FakeClient:
    def __init__(self, content="候选内容", latency_ms=15, error=None):
        self.calls = []
        self.content = content
        self.latency_ms = latency_ms
        self.error = error

    def chat(self, config, messages, max_tokens=None):
        self.calls.append((config, messages, max_tokens))
        if self.error:
            raise self.error
        return self.content, self.latency_ms


@pytest.fixture
def ai_store(monkeypatch):
    store = {}
    tasks = {}

    def fake_get(conn, user_id):
        row = store.get(user_id)
        return dict(row) if row else None

    def fake_upsert(conn, user_id, base_url, api_key_encrypted, api_key_hint, model, enabled):
        store[user_id] = {
            "user_id": user_id,
            "base_url": base_url,
            "api_key_encrypted": api_key_encrypted,
            "api_key_hint": api_key_hint,
            "model": model,
            "enabled": 1 if enabled else 0,
            "updated_at": datetime(2026, 12, 23, 12, 0, 0),
        }

    def fake_delete(conn, user_id):
        store.pop(user_id, None)

    monkeypatch.setattr(ai_repo, "get_user_ai_setting", fake_get)
    monkeypatch.setattr(ai_repo, "upsert_user_ai_setting", fake_upsert)
    monkeypatch.setattr(ai_repo, "delete_user_ai_setting", fake_delete)

    def fake_insert_task(
        conn,
        user_id,
        scene,
        task_type,
        source_type,
        source_id,
        provider_source,
        model,
        prompt_version,
        status,
        verification_status,
        request_excerpt,
        output_text,
        output_json,
        evidence,
        error_message,
        latency_ms,
    ):
        task_id = len(tasks) + 101
        tasks[task_id] = {
            "id": task_id,
            "user_id": user_id,
            "scene": scene,
            "task_type": task_type,
            "source_type": source_type,
            "source_id": source_id,
            "provider_source": provider_source,
            "model": model,
            "status": status,
            "verification_status": verification_status,
            "output_text": output_text,
            "output_json": output_json,
            "evidence": evidence,
            "error_message": error_message,
            "latency_ms": latency_ms,
        }
        return task_id

    monkeypatch.setattr(ai_repo, "insert_ai_task", fake_insert_task)
    store["_tasks"] = tasks
    return store


def _service(settings, client=None):
    return SuperMathAiService(FakeDb(), settings, client=client)


def test_save_provider_encrypts_key_masks_and_preserves_on_update(settings, ai_store):
    service = _service(settings)
    secret = "sk-1234567890abcdef"
    status = service.save_user_provider(
        7,
        {
            "base_url": "https://api.deepseek.com/v1/",
            "api_key": secret,
            "model": "deepseek-chat",
            "enabled": True,
        },
    )
    stored = ai_store[7]
    assert stored["base_url"] == "https://api.deepseek.com/v1"
    assert stored["api_key_encrypted"] != secret and secret not in stored["api_key_encrypted"]
    assert stored["api_key_hint"] == "cdef"
    assert status["effective_source"] == "user" and status["user_configured"] is True
    assert status["api_key_masked"] == "••••cdef"
    assert "api_key" not in status and secret not in str(status)
    encrypted_before = stored["api_key_encrypted"]
    updated = service.save_user_provider(
        7, {"base_url": "https://api.example.com/v1", "api_key": "", "model": "new-model", "enabled": True}
    )
    assert ai_store[7]["api_key_encrypted"] == encrypted_before
    assert ai_store[7]["base_url"] == "https://api.example.com/v1" and ai_store[7]["model"] == "new-model"
    assert updated["model"] == "new-model"


def test_save_provider_rejects_missing_key_http_and_unsafe_urls(settings, ai_store):
    service = _service(settings)
    with pytest.raises(ValueError, match="API Key"):
        service.save_user_provider(7, {"base_url": "https://api.example.com/v1", "api_key": "", "model": "m"})
    with pytest.raises(ValueError, match="HTTPS"):
        service.save_user_provider(
            7, {"base_url": "http://api.example.com/v1", "api_key": "sk-abcdefgh1234", "model": "m"}
        )
    with pytest.raises(ValueError, match="用户名或密码"):
        service.save_user_provider(
            7, {"base_url": "https://u:p@api.example.com/v1", "api_key": "sk-abcdefgh1234", "model": "m"}
        )
    local_settings = replace(settings, ai_allow_private_base_url=True)
    local_service = _service(local_settings)
    status = local_service.save_user_provider(
        7, {"base_url": "http://127.0.0.1:11434/v1/", "api_key": "sk-abcdefgh1234", "model": "local-model"}
    )
    assert status["base_url"] == "http://127.0.0.1:11434/v1" and status["effective_source"] == "user"


def test_provider_resolution_prefers_user_then_official_then_none(settings, ai_store):
    official_settings = replace(
        settings,
        ai_official_api_key="official-key",
        ai_official_model="official-model",
        ai_official_base_url="https://api.example.com/v1",
    )
    client = FakeClient(content="OK", latency_ms=21)
    service = _service(official_settings, client)
    official_status = service.get_provider_status(7)
    assert official_status["effective_source"] == "official" and official_status["official_available"] is True
    tested_official = service.test_provider(7)
    assert tested_official["provider_source"] == "official" and tested_official["model"] == "official-model"
    assert client.calls[-1][0].api_key == "official-key"
    service.save_user_provider(
        7,
        {"base_url": "https://api.deepseek.com/v1", "api_key": "sk-user-secret-9999", "model": "user-model"},
    )
    assert service.get_provider_status(7)["effective_source"] == "user"
    tested_user = service.test_provider(7)
    assert tested_user["provider_source"] == "user" and tested_user["model"] == "user-model"
    assert client.calls[-1][0].api_key == "sk-user-secret-9999"
    service.save_user_provider(
        7, {"base_url": "https://api.deepseek.com/v1", "api_key": "", "model": "user-model", "enabled": False}
    )
    assert service.get_provider_status(7)["effective_source"] == "official"
    assert service.test_provider(7)["provider_source"] == "official"
    service.delete_user_provider(7)
    assert service.get_provider_status(7)["user_configured"] is False
    no_official = _service(replace(official_settings, ai_official_api_key="", ai_official_model=""), client)
    assert no_official.get_provider_status(7)["effective_source"] == "none"
    with pytest.raises(ApiError) as exc:
        no_official.test_provider(7)
    assert exc.value.status_code == 503


def test_chat_uses_resolved_provider_and_marks_ai_generated(settings, ai_store):
    client = FakeClient(content="候选讲解", latency_ms=42)
    service = _service(settings, client)
    service.save_user_provider(
        7,
        {"base_url": "https://api.deepseek.com/v1", "api_key": "sk-user-secret-9999", "model": "user-model"},
    )
    result = service.chat(
        7,
        {"scene": "weekly_practice", "task_type": "hint", "prompt": "  这一步怎么继续？  ", "question_id": 5},
    )
    assert result["content"] == "候选讲解" and result["provider_source"] == "user"
    assert result["model"] == "user-model" and result["latency_ms"] == 42
    assert result["verification_status"] == "AI_GENERATED" and result["evidence"] == []
    config, messages, max_tokens = client.calls[-1]
    assert config.source == "user" and config.api_key == "sk-user-secret-9999" and max_tokens is None
    assert messages[1] == {"role": "user", "content": "这一步怎么继续？"}
    assert "AI_GENERATED" in messages[0]["content"] and "只给出当前步骤的追问或提示" in messages[0]["content"]
    assert "题目ID=5" in messages[0]["content"]


def test_provider_call_errors_map_to_api_errors(settings, ai_store):
    payload = {"base_url": "https://api.deepseek.com/v1", "api_key": "sk-user-secret-9999", "model": "m"}
    timeout_service = _service(settings, FakeClient(error=UpstreamTimeoutError("timeout")))
    timeout_service.save_user_provider(7, payload)
    with pytest.raises(ApiError) as timeout_exc:
        timeout_service.chat(7, {"prompt": "hi"})
    assert timeout_exc.value.status_code == 504
    bad_service = _service(settings, FakeClient(error=UpstreamError("认证失败")))
    bad_service.save_user_provider(7, payload)
    with pytest.raises(ApiError) as upstream_exc:
        bad_service.chat(7, {"prompt": "hi"})
    assert upstream_exc.value.status_code == 502 and "认证失败" in upstream_exc.value.message
