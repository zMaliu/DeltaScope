import copy
import json
from contextlib import contextmanager
from dataclasses import replace

import pytest
from app.core.config import Settings
from app.core.errors import ApiError
from app.modules.supermath_ai import repository as ai_repo
from app.modules.supermath_ai.client import CompletionResult
from app.modules.supermath_ai.context import PLACEHOLDER
from app.modules.supermath_ai.service import SuperMathAiService
from app.modules.supermath_ai.tools import ToolDependencies


class FakeDb:
    @contextmanager
    def connection(self):
        yield object()

    @contextmanager
    def transaction(self):
        yield object()


class ScriptedClient:
    """Scripted provider supporting tool calls, recording every messages snapshot."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def complete(self, config, messages, tools=None, max_tokens=None):
        self.calls.append(
            {"messages": copy.deepcopy(messages), "tools": copy.deepcopy(tools), "max_tokens": max_tokens}
        )
        if not self.script:
            raise AssertionError("script exhausted")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def chat(self, *args, **kwargs):  # pragma: no cover - agent path must be used
        raise AssertionError("plain chat() should not be called when complete() is available")


def _tool_call(call_id, name, args):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)},
    }


def _make_service(monkeypatch, client, deps=None, **overrides):
    tasks = []
    monkeypatch.setattr(ai_repo, "get_user_ai_setting", lambda conn, user_id: None)

    def fake_insert(conn, *args, **kwargs):
        tasks.append({"args": args, "kwargs": kwargs})
        return 700 + len(tasks)

    monkeypatch.setattr(ai_repo, "insert_ai_task", fake_insert)
    settings = replace(
        Settings(),
        token_secret="unit-secret",
        ai_official_api_key="sk-test",
        ai_official_model="deepseek-chat",
        ai_official_base_url="https://api.example.com/v1",
        **overrides,
    )
    return SuperMathAiService(FakeDb(), settings, client=client, tools=deps), tasks


def _mistake(user_id, keyword, limit):
    return [
        {
            "id": 9,
            "error_tag": "漏乘 r",
            "knowledge_point": "积分",
            "occurrence_count": 3,
            "confirmation_status": "confirmed",
            "confidence": "high",
            "error_detail": "面积元漏了 r",
        }
    ]


def test_chat_runs_tool_loop_merges_evidence_and_audits_trace(monkeypatch):
    recorded = {}

    def retrieve(user_id, keyword, limit):
        recorded["retrieve"] = (user_id, keyword, limit)
        return _mistake(user_id, keyword, limit)

    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=11,
                prompt_tokens=50,
                completion_tokens=7,
                tool_calls=[_tool_call("call_1", "search_my_mistakes", {"keyword": "积分", "limit": 2})],
            ),
            CompletionResult(content="你之前漏乘了因子 r，先写出面积元素。", latency_ms=9, prompt_tokens=80),
        ]
    )
    service, tasks = _make_service(monkeypatch, client, ToolDependencies(retrieve_mistakes=retrieve))
    result = service.chat(7, {"prompt": "为什么我总是算错面积分？", "knowledge_point_id": 3})
    assert recorded["retrieve"] == (7, "积分", 2)
    assert result["content"] == "你之前漏乘了因子 r，先写出面积元素。"
    assert result["provider_source"] == "official" and result["verification_status"] == "AI_GENERATED"
    assert result["evidence"] == [
        {
            "type": "personal_mistake",
            "id": 9,
            "title": "漏乘 r",
            "error_tag": "漏乘 r",
            "knowledge_point": "积分",
            "occurrence_count": 3,
            "confirmation_status": "confirmed",
            "confidence": "high",
        }
    ]
    assert result["latency_ms"] == 20
    assert result["tool_trace"] == [{"step": 1, "tool": "search_my_mistakes", "allowed": True, "ok": True}]

    first, second = client.calls
    names = [item["function"]["name"] for item in first["tools"]]
    assert names == ["search_my_mistakes", "search_knowledge_cards"]
    assert len(first["messages"]) == 2 and "只读学习工具" in first["messages"][0]["content"]
    assert [m["role"] for m in second["messages"]] == ["system", "user", "assistant", "tool"]
    assert second["messages"][2]["tool_calls"][0]["id"] == "call_1"
    tool_payload = json.loads(second["messages"][3]["content"])
    assert tool_payload["items"][0]["error_tag"] == "漏乘 r"
    assert second["messages"][3]["tool_call_id"] == "call_1"

    assert len(tasks) == 1
    args, kwargs = tasks[0]["args"], tasks[0]["kwargs"]
    assert args[0:6] == (7, "general", "chat", "chat", None, "official")
    assert args[7] == "v2" and args[8] == "succeeded"
    assert args[11] == "你之前漏乘了因子 r，先写出面积元素。"
    assert args[13] == result["evidence"]
    assert kwargs["tool_trace"] == result["tool_trace"]


def test_agent_denies_unlisted_tool_invalid_args_and_bad_json(monkeypatch):
    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=5,
                prompt_tokens=10,
                tool_calls=[
                    _tool_call("c1", "write_file", {"path": "/etc/passwd"}),
                    _tool_call("c2", "search_knowledge_cards", {"query": "积分", "limit": 99}),
                    _tool_call("c3", "search_my_mistakes", "not-json"),
                ],
            ),
            CompletionResult(content="好的，我直接回答。", latency_ms=6, prompt_tokens=20),
        ]
    )

    def fail_if_called(*args, **kwargs):  # pragma: no cover
        raise AssertionError("denied tools must not reach providers")

    service, tasks = _make_service(
        monkeypatch,
        client,
        ToolDependencies(retrieve_mistakes=fail_if_called, search_knowledge_cards=fail_if_called),
    )
    result = service.chat(7, {"prompt": "帮我改文件"})
    assert result["content"] == "好的，我直接回答。" and result["evidence"] == []
    assert [item["allowed"] for item in result["tool_trace"]] == [False, False, False]
    assert all(item["ok"] is False for item in result["tool_trace"])
    tool_messages = [m for m in client.calls[1]["messages"] if m["role"] == "tool"]
    assert len(tool_messages) == 3
    assert "当前不允许使用工具 write_file" in tool_messages[0]["content"]
    assert "[权限拒绝]" in tool_messages[1]["content"] and "不能大于 5" in tool_messages[1]["content"]
    assert "参数不是合法的 JSON" in tool_messages[2]["content"]
    assert tasks[0]["args"][8] == "succeeded"


def test_agent_reports_tool_exceptions_back_to_model_without_aborting(monkeypatch):
    def explode(user_id, keyword, limit):
        raise RuntimeError("db down")

    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=4,
                prompt_tokens=10,
                tool_calls=[_tool_call("c1", "search_my_mistakes", {"keyword": "积分"})],
            ),
            CompletionResult(content="检索暂不可用，先按题目条件分析。", latency_ms=4, prompt_tokens=15),
        ]
    )
    service, tasks = _make_service(monkeypatch, client, ToolDependencies(retrieve_mistakes=explode))
    result = service.chat(7, {"prompt": "看下我的错题"})
    assert result["content"].startswith("检索暂不可用")
    assert result["tool_trace"] == [
        {
            "step": 1,
            "tool": "search_my_mistakes",
            "allowed": True,
            "ok": False,
            "error": "Error: RuntimeError: db down",
        }
    ]
    tool_message = next(m for m in client.calls[1]["messages"] if m["role"] == "tool")
    assert "RuntimeError: db down" in tool_message["content"]
    assert tasks[0]["args"][8] == "succeeded"


def test_agent_stops_at_max_steps_and_records_failed_audit(monkeypatch):
    looping = CompletionResult(
        content="",
        latency_ms=3,
        prompt_tokens=12,
        tool_calls=[_tool_call("c1", "search_my_mistakes", {"keyword": "极限"})],
    )
    client = ScriptedClient([looping, looping])
    service, tasks = _make_service(
        monkeypatch, client, ToolDependencies(retrieve_mistakes=_mistake), ai_agent_max_steps=2
    )
    with pytest.raises(ApiError) as exc:
        service.chat(7, {"prompt": "反复调用工具"})
    assert exc.value.status_code == 502 and "步内未完成" in exc.value.message
    assert len(client.calls) == 2 and len(tasks) == 1
    assert tasks[0]["args"][8] == "failed" and "步内未完成" in tasks[0]["args"][14]


def test_agent_soft_limit_clears_old_tool_results(monkeypatch):
    steps = [
        CompletionResult(
            content="",
            latency_ms=1,
            prompt_tokens=120,
            tool_calls=[_tool_call(f"c{i}", "search_knowledge_cards", {"query": f"q{i}"})],
        )
        for i in range(4)
    ]
    steps.append(CompletionResult(content="完成", latency_ms=1, prompt_tokens=130))
    client = ScriptedClient(steps)
    service, _tasks = _make_service(
        monkeypatch,
        client,
        ToolDependencies(search_knowledge_cards=lambda query, limit: []),
        ai_agent_soft_token_limit=100,
        ai_agent_hard_token_limit=1000,
        ai_agent_max_steps=5,
    )
    result = service.chat(7, {"prompt": "查资料"})
    assert result["content"] == "完成"
    final_messages = client.calls[-1]["messages"]
    tool_messages = [m for m in final_messages if m["role"] == "tool"]
    assert len(tool_messages) == 4
    assert tool_messages[0]["content"] == PLACEHOLDER
    assert all('"items": []' in m["content"] for m in tool_messages[1:])


def test_agent_hard_token_limit_stops_before_next_model_call(monkeypatch):
    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=1,
                prompt_tokens=80,
                tool_calls=[_tool_call("c1", "search_my_mistakes", {"keyword": "极限"})],
            ),
            CompletionResult(content="不应被调用", latency_ms=1, prompt_tokens=90),
        ]
    )
    service, tasks = _make_service(
        monkeypatch,
        client,
        ToolDependencies(retrieve_mistakes=_mistake),
        ai_agent_soft_token_limit=50,
        ai_agent_hard_token_limit=50,
    )
    with pytest.raises(ApiError) as exc:
        service.chat(7, {"prompt": "查错题"})
    assert exc.value.status_code == 502 and "超出预算" in exc.value.message
    assert len(client.calls) == 1 and tasks[0]["args"][8] == "failed"


def test_typed_weekly_review_uses_personal_mistake_tool_and_merges_evidence(monkeypatch):
    review = {
        "summary": "整体思路正确，注意面积元素。",
        "steps": [],
        "mistakes": [],
        "next_step": "再练面积元。",
    }
    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=7,
                prompt_tokens=40,
                tool_calls=[_tool_call("c1", "search_my_mistakes", {"keyword": "积分", "limit": 3})],
            ),
            CompletionResult(content=json.dumps(review, ensure_ascii=False), latency_ms=8, prompt_tokens=60),
        ]
    )
    service, tasks = _make_service(monkeypatch, client, ToolDependencies(retrieve_mistakes=_mistake))
    result = service.generate_weekly_review(
        7,
        submission_id=81,
        question_title="极坐标",
        question_content="计算二重积分",
        answer_text="dr dtheta",
        knowledge_points=["积分"],
        graded=False,
    )
    assert result["review"]["summary"] == review["summary"]
    assert [item["function"]["name"] for item in client.calls[0]["tools"]] == ["search_my_mistakes"]
    assert (
        "可用于检索" in client.calls[0]["messages"][0]["content"]
        or "只读检索工具" in client.calls[0]["messages"][0]["content"]
    )
    evidence = result["task"]["evidence"]
    assert len(evidence) == 1 and evidence[0]["type"] == "personal_mistake" and evidence[0]["id"] == 9
    assert tasks[0]["args"][1:6] == ("weekly_practice", "review", "weekly_submission", 81, "official")
    assert tasks[0]["kwargs"]["tool_trace"] == [
        {"step": 1, "tool": "search_my_mistakes", "allowed": True, "ok": True}
    ]
    assert tasks[0]["args"][12] == review


def test_typed_study_turn_exposes_both_read_tools_and_returns_merged_evidence(monkeypatch):
    turn = {"message": "先判断换元后的积分范围。", "verdict": "", "next_action": "continue", "hint_level": 1}
    client = ScriptedClient(
        [
            CompletionResult(
                content="",
                latency_ms=6,
                prompt_tokens=40,
                tool_calls=[_tool_call("c1", "search_knowledge_cards", {"query": "极坐标"})],
            ),
            CompletionResult(content=json.dumps(turn, ensure_ascii=False), latency_ms=6, prompt_tokens=50),
        ]
    )
    deps = ToolDependencies(
        retrieve_mistakes=_mistake,
        search_knowledge_cards=lambda query, limit: [
            {
                "id": 4,
                "title": "极坐标换元",
                "summary": "先定限再积分",
                "knowledge_point": "积分",
                "version": 2,
            }
        ],
    )
    service, _tasks = _make_service(monkeypatch, client, deps)
    result = service.run_study_turn(
        7,
        session_id=12,
        mode="tiered_hint",
        topic="极坐标",
        course="微积分",
        phase="solve",
        attempts=2,
        allowed_hint=1,
        solution_allowed=False,
        evidence=[],
        evidence_text="暂无",
        focus="请给提示",
    )
    assert [item["function"]["name"] for item in client.calls[0]["tools"]] == [
        "search_my_mistakes",
        "search_knowledge_cards",
    ]
    assert result["result"]["message"] == turn["message"] and result["result"]["hint_level"] == 1
    assert len(result["evidence"]) == 1
    assert result["evidence"][0] == {
        "type": "knowledge_card",
        "id": 4,
        "title": "极坐标换元",
        "knowledge_point": "积分",
        "version": 2,
    }
