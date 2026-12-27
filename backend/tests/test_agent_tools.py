import json
import urllib.request

import pytest
from app.modules.supermath_ai.agent_loop import parse_tool_arguments
from app.modules.supermath_ai.client import (
    OpenAICompatibleClient,
    ProviderConfig,
    UpstreamError,
)
from app.modules.supermath_ai.context import (
    PLACEHOLDER,
    clear_old_tool_results,
    truncate_tool_result,
)
from app.modules.supermath_ai.tools import (
    GET_WEEKLY_QUESTION,
    SEARCH_KNOWLEDGE_CARDS,
    SEARCH_MY_MISTAKES,
    PermissionManager,
    Risk,
    Tool,
    ToolDependencies,
    ToolRegistry,
    build_default_registry,
    validate_arguments,
)


def _ok_tool(name="echo"):
    return Tool(
        name=name,
        description="echo",
        parameters={
            "type": "object",
            "properties": {
                "text": {"type": "string", "maxLength": 20},
                "limit": {"type": "integer", "minimum": 1, "maximum": 5},
            },
            "required": ["text"],
            "additionalProperties": False,
        },
        func=lambda user_id, **kwargs: {"user_id": user_id, **kwargs},
        risk=Risk.SAFE,
    )


def test_truncate_tool_result_keeps_head_and_tail():
    text = "A" * 50 + "B" * 100 + "C" * 50
    truncated = truncate_tool_result(text, 60)
    assert truncated.startswith("A" * 30) and truncated.endswith("C" * 30)
    assert "中间省略" in truncated and len(truncated) < len(text)
    assert truncate_tool_result("short", 60) == "short"


def test_clear_old_tool_results_keeps_recent_and_protected_prefixes():
    messages = [
        {"role": "system", "content": "s"},
        {"role": "user", "content": "u"},
    ] + [{"role": "tool", "tool_call_id": f"c{i}", "content": f"result-{i}"} for i in range(5)]
    messages.insert(3, {"role": "tool", "tool_call_id": "skill", "content": "[skill] keep me"})
    cleared = clear_old_tool_results(messages, keep=2)
    assert cleared == 3
    contents = [m["content"] for m in messages if m["role"] == "tool"]
    assert contents[0] == PLACEHOLDER and contents[1] == "[skill] keep me"
    assert contents[2:4] == [PLACEHOLDER, PLACEHOLDER]
    assert contents[4:] == ["result-3", "result-4"]
    assert clear_old_tool_results(messages, keep=2) == 0


def test_validate_arguments_enforces_schema():
    tool = _ok_tool()
    assert validate_arguments(tool, {"text": "hi", "limit": 3}) is None
    assert "缺少必填参数" in validate_arguments(tool, {})
    assert "不支持的参数" in validate_arguments(tool, {"text": "hi", "evil": 1})
    assert "整数" in validate_arguments(tool, {"text": "hi", "limit": "3"})
    assert "不能大于" in validate_arguments(tool, {"text": "hi", "limit": 6})
    assert "不能超过" in validate_arguments(tool, {"text": "x" * 21})


def test_registry_execute_never_raises_and_bounds_errors():
    registry = ToolRegistry()
    registry.register(_ok_tool())
    assert registry.execute("missing", {}, 7).ok is False
    assert "不存在工具" in registry.execute("missing", {}, 7).text
    bad = registry.execute("echo", {"text": "hi", "limit": 9}, 7)
    assert bad.ok is False and "Error:" in bad.text
    ok = registry.execute("echo", {"text": "hi"}, 7)
    assert ok.ok is True and json.loads(ok.text) == {"user_id": 7, "text": "hi"}

    def explode(user_id, **kwargs):
        raise RuntimeError("provider down")

    registry.register(Tool(name="boom", description="x", parameters={"type": "object"}, func=explode))
    outcome = registry.execute("boom", {}, 7)
    assert outcome.ok is False and "RuntimeError: provider down" in outcome.text


def test_builtin_tools_are_read_only_and_scoped_to_current_user():
    calls = {}

    def retrieve(user_id, keyword, limit):
        calls["mistakes"] = (user_id, keyword, limit)
        return [
            {
                "id": 9,
                "error_tag": "漏乘雅可比因子",
                "knowledge_point": "积分",
                "occurrence_count": 3,
                "confirmation_status": "confirmed",
                "confidence": "high",
                "error_detail": "面积元漏了 r",
            }
        ]

    def cards(query, limit):
        calls["cards"] = (query, limit)
        return [
            {
                "id": 4,
                "title": "极坐标换元",
                "summary": "先定限再积分",
                "knowledge_point": "积分",
                "version": 2,
            }
        ]

    def question(question_id):
        calls["question"] = question_id
        return {
            "id": question_id,
            "title": "极坐标",
            "content": "计算二重积分",
            "deadline": "2026-12-31 12:00:00",
            "status": "published",
        }

    registry = build_default_registry(
        ToolDependencies(retrieve_mistakes=retrieve, search_knowledge_cards=cards, get_question=question)
    )
    assert all(tool.risk is Risk.SAFE for tool in (registry.get(n) for n in registry.names()))
    schemas = registry.schemas([SEARCH_MY_MISTAKES, SEARCH_KNOWLEDGE_CARDS, GET_WEEKLY_QUESTION])
    assert [item["function"]["name"] for item in schemas] == [
        SEARCH_MY_MISTAKES,
        SEARCH_KNOWLEDGE_CARDS,
        GET_WEEKLY_QUESTION,
    ]
    outcome = registry.execute(SEARCH_MY_MISTAKES, {"keyword": " 积分 ", "limit": 2}, 7)
    assert calls["mistakes"] == (7, "积分", 2)
    payload = json.loads(outcome.text)
    assert payload["items"][0]["error_tag"] == "漏乘雅可比因子"
    assert outcome.evidence == [
        {
            "type": "personal_mistake",
            "id": 9,
            "title": "漏乘雅可比因子",
            "error_tag": "漏乘雅可比因子",
            "knowledge_point": "积分",
            "occurrence_count": 3,
            "confirmation_status": "confirmed",
            "confidence": "high",
        }
    ]
    card_outcome = registry.execute(SEARCH_KNOWLEDGE_CARDS, {"query": "积分"}, 7)
    assert calls["cards"] == ("积分", 3) and card_outcome.evidence[0]["type"] == "knowledge_card"
    question_outcome = registry.execute(GET_WEEKLY_QUESTION, {"question_id": 5}, 7)
    assert calls["question"] == 5 and json.loads(question_outcome.text)["question"]["title"] == "极坐标"


def test_builtin_tools_report_missing_providers_and_unpublished_questions():
    registry = build_default_registry(
        ToolDependencies(
            get_question=lambda question_id: {"id": question_id, "title": "草稿", "status": "draft"}
        )
    )
    assert "暂不可用" in registry.execute(SEARCH_MY_MISTAKES, {}, 7).text
    assert "暂不可用" in registry.execute(SEARCH_KNOWLEDGE_CARDS, {"query": "极限"}, 7).text
    hidden = registry.execute(GET_WEEKLY_QUESTION, {"question_id": 5}, 7)
    assert hidden.ok is True and "题目不存在或暂不可用" in hidden.text


def test_permission_manager_hard_limits_risk_and_confirmation():
    registry = ToolRegistry()
    registry.register(_ok_tool("read"))
    confirm_calls = []

    def ask_yes(name, args):
        confirm_calls.append((name, args))
        return "y", ""

    registry.register(
        Tool(
            name="write",
            description="w",
            parameters={"type": "object"},
            func=lambda **k: {},
            risk=Risk.CONFIRM,
            rememberable=True,
        )
    )
    registry.register(
        Tool(name="deny", description="d", parameters={"type": "object"}, func=lambda **k: {}, risk=Risk.DENY)
    )

    read_only = PermissionManager(registry, ask=ask_yes, mode="read_only")
    assert read_only.check("read", {"text": "hi"}).allowed is True
    blocked = read_only.check("write", {})
    assert blocked.allowed is False and "只读模式" in blocked.reason and confirm_calls == []
    assert read_only.check("deny", {}).allowed is False
    assert read_only.check("unknown", {}).allowed is False
    assert read_only.check("read", {"text": "x" * 21}).allowed is False

    no_channel = PermissionManager(registry, ask=None, mode="normal")
    denied = no_channel.check("write", {})
    assert denied.allowed is False and "默认拒绝" in denied.reason

    interactive = PermissionManager(registry, ask=lambda name, args: ("a", ""), mode="normal")
    assert interactive.check("write", {}).allowed is True
    assert interactive.check("write", {}).allowed is True and confirm_calls == []
    interactive.always_allowed.clear()
    interactive.ask = lambda name, args: ("n", "不想写")
    rejected = interactive.check("write", {})
    assert rejected.allowed is False and "不想写" in rejected.reason


def test_parse_tool_arguments_handles_blank_valid_and_invalid():
    assert parse_tool_arguments(None) == ({}, "")
    assert parse_tool_arguments("{}") == ({}, "")
    assert parse_tool_arguments('{"query": "积分"}') == ({"query": "积分"}, "")
    assert parse_tool_arguments("not json")[0] is None
    assert parse_tool_arguments("[1, 2]")[0] is None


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
    def __init__(self, data):
        self.data = data
        self.request = None

    def open(self, request, timeout=None):
        self.request = request
        return _FakeResponse(self.data)


def _patch_transport(monkeypatch, body):
    opener = _FakeOpener(json.dumps(body).encode("utf-8"))
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: opener)
    monkeypatch.setattr(
        "app.modules.supermath_ai.client.ensure_host_allowed",
        lambda base_url, allow_private, trusted_hosts=(): None,
    )
    return opener


def test_client_complete_sends_tools_and_returns_tool_calls_usage_and_reasoning(monkeypatch):
    body = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "reasoning_content": "先查个人错题",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "search_my_mistakes", "arguments": '{"keyword":"积分"}'},
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
        "usage": {"prompt_tokens": 120, "completion_tokens": 18},
    }
    opener = _patch_transport(monkeypatch, body)
    client = OpenAICompatibleClient(allow_private_base_url=True)
    config = ProviderConfig(
        source="official", base_url="https://api.example.com/v1", api_key="sk-x", model="m"
    )
    tools = [
        {"type": "function", "function": {"name": "search_my_mistakes", "parameters": {"type": "object"}}}
    ]
    result = client.complete(config, [{"role": "user", "content": "hi"}], tools=tools, max_tokens=64)
    payload = json.loads(opener.request.data.decode("utf-8"))
    assert payload["tools"] == tools and payload["max_tokens"] == 64
    assert result.content == "" and result.prompt_tokens == 120 and result.completion_tokens == 18
    assert result.tool_calls[0]["id"] == "call_1"
    assert result.tool_calls[0]["function"]["name"] == "search_my_mistakes"
    assert result.finish_reason == "tool_calls" and result.reasoning_content == "先查个人错题"
    message = result.assistant_message()
    assert message["role"] == "assistant" and message["reasoning_content"] == "先查个人错题"
    assert message["tool_calls"][0]["function"]["arguments"] == '{"keyword":"积分"}'
    with pytest.raises(UpstreamError, match="未返回有效内容"):
        client.chat(config, [{"role": "user", "content": "hi"}])


def test_client_complete_rejects_empty_reply_and_keeps_plain_chat_payload(monkeypatch):
    opener = _patch_transport(monkeypatch, {"choices": [{"message": {"content": " OK "}}]})
    client = OpenAICompatibleClient(allow_private_base_url=True)
    config = ProviderConfig(source="user", base_url="https://api.example.com/v1", api_key="sk-x", model="m")
    content, latency = client.chat(config, [{"role": "user", "content": "hi"}])
    payload = json.loads(opener.request.data.decode("utf-8"))
    assert content == "OK" and isinstance(latency, int)
    assert "tools" not in payload and "max_tokens" not in payload
    _patch_transport(monkeypatch, {"choices": [{"message": {"content": "   "}}]})
    with pytest.raises(UpstreamError, match="未返回有效内容"):
        client.complete(config, [{"role": "user", "content": "hi"}])
