import io
import json
import urllib.error
import urllib.request

import pytest
from app.modules.supermath_ai.client import (
    OpenAICompatibleClient,
    ProviderConfig,
    UpstreamError,
    UpstreamTimeoutError,
    ensure_host_allowed,
    normalize_base_url,
)


def test_normalize_base_url_rules():
    assert normalize_base_url(" https://api.example.com/v1/ ") == "https://api.example.com/v1"
    with pytest.raises(ValueError, match="HTTPS"):
        normalize_base_url("http://api.example.com/v1")
    assert normalize_base_url("http://127.0.0.1:11434/v1/", allow_private=True) == "http://127.0.0.1:11434/v1"
    with pytest.raises(ValueError, match="查询参数"):
        normalize_base_url("https://api.example.com/v1?x=1")
    with pytest.raises(ValueError, match="http"):
        normalize_base_url("ftp://api.example.com/v1")


def test_private_hosts_blocked_unless_allowed():
    with pytest.raises(UpstreamError, match="内网、本地或保留地址"):
        ensure_host_allowed("https://127.0.0.1/v1", allow_private=False)
    ensure_host_allowed("https://127.0.0.1/v1", allow_private=True)
    with pytest.raises(UpstreamError, match="内网、本地或保留地址"):
        ensure_host_allowed("https://198.18.0.99/v1", allow_private=False)


def test_explicit_trusted_hostname_bypasses_fake_ip_guard_only_for_that_host():
    ensure_host_allowed(
        "https://api.deepseek.com/v1", allow_private=False, trusted_hosts=("API.DEEPSEEK.COM",)
    )
    with pytest.raises(UpstreamError, match="内网、本地或保留地址"):
        ensure_host_allowed(
            "https://198.18.0.99/v1", allow_private=False, trusted_hosts=("api.deepseek.com",)
        )


class _FakeResponse:
    def __init__(self, payload):
        self._data = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return self._data


class _FakeOpener:
    def __init__(self, data=None, error=None):
        self.data = data
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout=None):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return _FakeResponse(self.data)


def test_openai_compatible_client_posts_chat_completions(monkeypatch):
    body = json.dumps({"choices": [{"message": {"content": " OK "}}]}).encode("utf-8")
    opener = _FakeOpener(data=body)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: opener)
    monkeypatch.setattr(
        "app.modules.supermath_ai.client.ensure_host_allowed",
        lambda base_url, allow_private, trusted_hosts=(): None,
    )
    client = OpenAICompatibleClient(timeout_seconds=12, allow_private_base_url=True)
    config = ProviderConfig(
        source="user", base_url="https://api.example.com/v1", api_key="sk-test-secret", model="demo-model"
    )
    content, latency_ms = client.chat(config, [{"role": "user", "content": "hello"}], max_tokens=16)
    assert content == "OK" and isinstance(latency_ms, int)
    assert opener.request.full_url == "https://api.example.com/v1/chat/completions"
    assert opener.request.get_method() == "POST"
    assert opener.request.get_header("Authorization") == "Bearer sk-test-secret"
    payload = json.loads(opener.request.data.decode("utf-8"))
    assert payload["model"] == "demo-model" and payload["max_tokens"] == 16 and payload["stream"] is False
    assert opener.timeout == 12


def test_openai_compatible_client_maps_upstream_failures(monkeypatch):
    config = ProviderConfig(
        source="user", base_url="https://api.example.com/v1", api_key="sk-test-secret", model="m"
    )
    monkeypatch.setattr(
        "app.modules.supermath_ai.client.ensure_host_allowed",
        lambda base_url, allow_private, trusted_hosts=(): None,
    )
    http_error = urllib.error.HTTPError(
        "https://api.example.com/v1/chat/completions", 401, "Unauthorized", {}, io.BytesIO(b"")
    )
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: _FakeOpener(error=http_error))
    with pytest.raises(UpstreamError, match="认证失败"):
        OpenAICompatibleClient().chat(config, [{"role": "user", "content": "hi"}])
    monkeypatch.setattr(
        urllib.request, "build_opener", lambda *handlers: _FakeOpener(error=TimeoutError("timed out"))
    )
    with pytest.raises(UpstreamTimeoutError):
        OpenAICompatibleClient(timeout_seconds=1).chat(config, [{"role": "user", "content": "hi"}])
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: _FakeOpener(data=b"not-json"))
    with pytest.raises(UpstreamError, match="格式无法解析"):
        OpenAICompatibleClient().chat(config, [{"role": "user", "content": "hi"}])
