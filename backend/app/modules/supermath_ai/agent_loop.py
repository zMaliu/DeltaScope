"""Bounded tool-calling loop for SuperMath AI.

Borrowed from NamiAgent's agent.py: call the model with tool schemas, execute
requested tools through permission checks, append tool results to the context
and call the model again until it answers or the step budget runs out.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.modules.supermath_ai.client import CompletionResult, ProviderConfig
from app.modules.supermath_ai.context import (
    HARD_TOKEN_LIMIT,
    KEEP_RECENT_TOOL_RESULTS,
    MAX_TOOL_CHARS,
    SOFT_TOKEN_LIMIT,
    clear_old_tool_results,
    estimate_tokens,
    truncate_tool_result,
)
from app.modules.supermath_ai.tools import PermissionManager, ToolOutcome, ToolRegistry


class AgentLoopError(Exception):
    """The tool loop could not produce a final answer within its step/context budget."""


@dataclass
class AgentRunResult:
    content: str
    latency_ms: int
    model_calls: int
    tool_trace: List[Dict[str, Any]] = field(default_factory=list)
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0


def parse_tool_arguments(raw: Any) -> Tuple[Optional[Dict[str, Any]], str]:
    """Parse tool_call.function.arguments; returns (args, error)."""
    if raw is None:
        return {}, ""
    if isinstance(raw, dict):
        return raw, ""
    text = str(raw).strip()
    if not text:
        return {}, ""
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return None, "参数不是合法的 JSON"
    if not isinstance(parsed, dict):
        return None, "参数必须是 JSON 对象"
    return parsed, ""


class AgentLoop:
    """Run one user turn as a bounded sequence of model calls and read-only tool calls."""

    def __init__(
        self,
        client: Any,
        registry: ToolRegistry,
        permissions: PermissionManager,
        *,
        max_steps: int = 5,
        soft_token_limit: int = SOFT_TOKEN_LIMIT,
        hard_token_limit: int = HARD_TOKEN_LIMIT,
        tool_result_max_chars: int = MAX_TOOL_CHARS,
    ) -> None:
        self._client = client
        self._registry = registry
        self._permissions = permissions
        self._max_steps = max(1, int(max_steps))
        self._soft_limit = max(1, int(soft_token_limit))
        self._hard_limit = max(self._soft_limit, int(hard_token_limit))
        self._tool_result_max_chars = max(100, int(tool_result_max_chars))

    def run(
        self,
        config: ProviderConfig,
        *,
        system_prompt: str,
        user_prompt: str,
        tool_names: Sequence[str],
        user_id: int,
        max_tokens: Optional[int] = None,
    ) -> AgentRunResult:
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        sent_names = [name for name in dict.fromkeys(tool_names) if self._registry.get(name) is not None]
        allowed_names = set(sent_names)
        schemas = self._registry.schemas(sent_names) if sent_names else None
        trace: List[Dict[str, Any]] = []
        evidence: List[Dict[str, Any]] = []
        started = time.monotonic()
        latency_ms = 0
        model_calls = 0
        prompt_tokens = 0
        completion_tokens = 0
        for step in range(1, self._max_steps + 1):
            if prompt_tokens > self._hard_limit:
                raise AgentLoopError("上下文超出预算，已停止本次任务")
            if prompt_tokens > self._soft_limit:
                clear_old_tool_results(messages, keep=KEEP_RECENT_TOOL_RESULTS)
            result: CompletionResult = self._client.complete(
                config, messages, tools=schemas, max_tokens=max_tokens
            )
            model_calls += 1
            latency_ms += int(result.latency_ms or 0)
            prompt_tokens = int(result.prompt_tokens or 0) or estimate_tokens(messages)
            completion_tokens += int(result.completion_tokens or 0)
            messages.append(result.assistant_message())
            if not result.tool_calls:
                content = (result.content or "").strip()
                if not content:
                    raise AgentLoopError("AI 未返回有效内容")
                return AgentRunResult(
                    content=content,
                    latency_ms=latency_ms or int((time.monotonic() - started) * 1000),
                    model_calls=model_calls,
                    tool_trace=trace,
                    evidence=evidence,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                )
            for index, call in enumerate(result.tool_calls):
                function = call.get("function") or {}
                name = str(function.get("name") or "").strip()
                call_id = str(call.get("id") or f"call_{step}_{index}")
                entry: Dict[str, Any] = {"step": step, "tool": name, "allowed": False, "ok": False}
                outcome: ToolOutcome
                if name not in allowed_names:
                    outcome = ToolOutcome(text=f"Error: 当前不允许使用工具 {name}", ok=False)
                else:
                    args, arg_error = parse_tool_arguments(function.get("arguments"))
                    if args is None:
                        outcome = ToolOutcome(text=f"Error: {arg_error}", ok=False)
                    else:
                        decision = self._permissions.check(name, args)
                        if not decision.allowed:
                            outcome = ToolOutcome(text=f"[权限拒绝] {decision.reason}", ok=False)
                        else:
                            outcome = self._registry.execute(name, args, user_id)
                            entry["allowed"] = True
                            entry["ok"] = bool(outcome.ok)
                            for item in outcome.evidence:
                                if item not in evidence:
                                    evidence.append(item)
                tool_text = truncate_tool_result(outcome.text, self._tool_result_max_chars)
                if not outcome.ok:
                    entry["error"] = tool_text[:200]
                trace.append(entry)
                messages.append({"role": "tool", "tool_call_id": call_id, "content": tool_text})
        raise AgentLoopError(f"AI 在 {self._max_steps} 步内未完成，已停止本次任务")
