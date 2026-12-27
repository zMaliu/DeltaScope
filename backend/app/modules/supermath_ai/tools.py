"""Read-only tool registry and risk-graded permissions for SuperMath AI.

Pattern borrowed from NamiAgent's tools.py / permissions.py:
- tools are registered with a JSON schema and executed through one executor;
- the executor never raises and always returns text for the model;
- every call passes hard limits -> risk level -> (optional) human confirmation.

All built-in tools are read-only and receive the current user's id from the
service, never from model arguments. Write operations stay in the business
modules behind explicit student/author actions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

SEARCH_MY_MISTAKES = "search_my_mistakes"
SEARCH_KNOWLEDGE_CARDS = "search_knowledge_cards"
GET_WEEKLY_QUESTION = "get_weekly_question"


class Risk(Enum):
    SAFE = "safe"
    CONFIRM = "confirm"
    DENY = "deny"


@dataclass
class ToolOutcome:
    text: str
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    ok: bool = True


@dataclass
class Decision:
    allowed: bool
    reason: str = ""


@dataclass
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    func: Callable[..., Dict[str, Any]]
    risk: Risk = Risk.SAFE
    rememberable: bool = False

    def schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def validate_arguments(tool: Tool, args: Any) -> Optional[str]:
    """Validate model-supplied arguments against the tool's JSON schema subset."""
    if not isinstance(args, dict):
        return "参数必须是 JSON 对象"
    schema = tool.parameters
    properties = schema.get("properties") or {}
    required = schema.get("required") or []
    for key in required:
        if key not in args or args[key] is None:
            return f"缺少必填参数 {key}"
        if isinstance(args[key], str) and not args[key].strip():
            return f"缺少必填参数 {key}"
    for key, value in args.items():
        if key not in properties:
            return f"不支持的参数 {key}"
        spec = properties[key]
        expected = spec.get("type")
        if expected == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                return f"参数 {key} 必须是整数"
            if "minimum" in spec and value < spec["minimum"]:
                return f"参数 {key} 不能小于 {spec['minimum']}"
            if "maximum" in spec and value > spec["maximum"]:
                return f"参数 {key} 不能大于 {spec['maximum']}"
        elif expected == "string":
            if not isinstance(value, str):
                return f"参数 {key} 必须是字符串"
            if "maxLength" in spec and len(value) > spec["maxLength"]:
                return f"参数 {key} 不能超过 {spec['maxLength']} 个字符"
        elif expected == "boolean":
            if not isinstance(value, bool):
                return f"参数 {key} 必须是布尔值"
        if isinstance(value, str) and "enum" in spec and value not in spec["enum"]:
            return f"参数 {key} 只能是 {'/'.join(spec['enum'])}"
    return None


class ToolRegistry:
    """Tool table with schema listing and a single fault-tolerant executor."""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def names(self) -> List[str]:
        return list(self._tools)

    def schemas(self, names: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
        if names is None:
            chosen = list(self._tools.values())
        else:
            chosen = [self._tools[name] for name in names if name in self._tools]
        return [tool.schema() for tool in chosen]

    def execute(self, name: str, args: Dict[str, Any], user_id: int) -> ToolOutcome:
        tool = self._tools.get(name)
        if tool is None:
            return ToolOutcome(text=f"Error: 不存在工具 '{name}'", ok=False)
        error = validate_arguments(tool, args)
        if error:
            return ToolOutcome(text=f"Error: {error}", ok=False)
        try:
            payload = tool.func(user_id=user_id, **args)
        except Exception as exc:  # noqa: BLE001 - tool failures are reported back to the model
            return ToolOutcome(text=f"Error: {type(exc).__name__}: {exc}", ok=False)
        if not isinstance(payload, dict):
            payload = {"result": payload}
        evidence = payload.get("evidence")
        evidence_list = (
            [item for item in evidence if isinstance(item, dict)] if isinstance(evidence, list) else []
        )
        public = {key: value for key, value in payload.items() if key != "evidence"}
        return ToolOutcome(text=json.dumps(public, ensure_ascii=False, default=str), evidence=evidence_list)


class PermissionManager:
    """Hard limits -> risk grade -> human confirmation (fail closed without a confirmation channel)."""

    def __init__(
        self,
        registry: ToolRegistry,
        ask: Optional[Callable[[str, Dict[str, Any]], Tuple[str, str]]] = None,
        mode: str = "read_only",
    ) -> None:
        self._registry = registry
        self.ask = ask
        self.mode = mode
        self.always_allowed: Set[str] = set()

    def check(self, name: str, args: Any) -> Decision:
        tool = self._registry.get(name)
        if tool is None:
            return Decision(False, f"不存在工具 {name}")
        error = validate_arguments(tool, args)
        if error:
            return Decision(False, error)
        risk = tool.risk
        if risk is Risk.DENY:
            return Decision(False, f"工具 {name} 被策略禁用")
        if self.mode == "read_only" and risk is not Risk.SAFE:
            return Decision(False, "当前为只读模式，只能调用只读工具")
        if risk is Risk.SAFE or name in self.always_allowed:
            return Decision(True)
        if self.ask is None:
            return Decision(False, "该操作需要人工确认，但当前没有确认通道，已默认拒绝")
        answer, note = self.ask(name, args)
        if answer == "a" and tool.rememberable:
            self.always_allowed.add(name)
            return Decision(True)
        if answer in ("y", "a"):
            return Decision(True)
        message = "用户拒绝了这次操作"
        if note:
            message += f"：{note}"
        return Decision(False, message)


@dataclass(frozen=True)
class ToolDependencies:
    """Read-only callables injected by the composition root from other modules' public APIs."""

    retrieve_mistakes: Optional[Callable[[int, str, int], List[Dict[str, Any]]]] = None
    search_knowledge_cards: Optional[Callable[[str, int], List[Dict[str, Any]]]] = None
    get_question: Optional[Callable[[int], Optional[Dict[str, Any]]]] = None


def _clip(value: Any, limit: int) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _mistake_item(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": int(row["id"]),
        "error_tag": _clip(row.get("error_tag"), 128),
        "knowledge_point": _clip(row.get("knowledge_point"), 128),
        "occurrence_count": int(row.get("occurrence_count") or 1),
        "confirmation_status": _clip(row.get("confirmation_status"), 24) or "pending",
        "confidence": _clip(row.get("confidence"), 16) or "medium",
        "detail": _clip(row.get("error_detail"), 240),
    }


def _card_item(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": int(row["id"]),
        "title": _clip(row.get("title"), 128),
        "summary": _clip(row.get("summary"), 300),
        "knowledge_point": _clip(row.get("knowledge_point"), 128),
        "version": int(row.get("version") or 1),
    }


def build_default_registry(deps: Optional[ToolDependencies] = None) -> ToolRegistry:
    """Build the built-in read-only learning toolset bound to injected data providers."""
    registry = ToolRegistry()
    resolved = deps or ToolDependencies()

    def search_my_mistakes(user_id: int, keyword: str = "", limit: int = 4) -> Dict[str, Any]:
        if resolved.retrieve_mistakes is None:
            return {"error": "个人错题检索暂不可用"}
        rows = resolved.retrieve_mistakes(user_id, keyword.strip(), limit) or []
        items = [_mistake_item(row) for row in rows[:limit]]
        evidence = [
            {
                "type": "personal_mistake",
                "id": item["id"],
                "title": item["error_tag"],
                "error_tag": item["error_tag"],
                "knowledge_point": item["knowledge_point"],
                "occurrence_count": item["occurrence_count"],
                "confirmation_status": item["confirmation_status"],
                "confidence": item["confidence"],
            }
            for item in items
        ]
        return {"items": items, "evidence": evidence}

    def search_knowledge_cards(user_id: int, query: str, limit: int = 3) -> Dict[str, Any]:
        if resolved.search_knowledge_cards is None:
            return {"error": "公共知识卡检索暂不可用"}
        rows = resolved.search_knowledge_cards(query.strip(), limit) or []
        items = [_card_item(row) for row in rows[:limit]]
        evidence = [
            {
                "type": "knowledge_card",
                "id": item["id"],
                "title": item["title"],
                "knowledge_point": item["knowledge_point"],
                "version": item["version"],
            }
            for item in items
        ]
        return {"items": items, "evidence": evidence}

    def get_weekly_question(user_id: int, question_id: int) -> Dict[str, Any]:
        if resolved.get_question is None:
            return {"error": "周题信息暂不可用"}
        question = resolved.get_question(question_id)
        if not question or question.get("status") != "published":
            return {"error": "题目不存在或暂不可用"}
        deadline = question.get("deadline")
        return {
            "question": {
                "id": int(question["id"]),
                "title": _clip(question.get("title"), 128),
                "content": _clip(question.get("content"), 1500),
                "deadline": str(deadline) if deadline is not None else "",
            },
            "evidence": [
                {
                    "type": "weekly_question",
                    "id": int(question["id"]),
                    "title": _clip(question.get("title"), 128),
                }
            ],
        }

    registry.register(
        Tool(
            name=SEARCH_MY_MISTAKES,
            description=(
                "检索当前登录学生本人的错题本记录（错因、知识点、出现次数、确认状态）。"
                "仅在需要个人历史易错点作为依据时调用；只能访问当前学生自己的数据。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "知识点或错因关键词，留空表示按确认状态和出现次数取最近记录",
                        "maxLength": 80,
                    },
                    "limit": {
                        "type": "integer",
                        "description": "最多返回条数（1-5）",
                        "minimum": 1,
                        "maximum": 5,
                    },
                },
                "additionalProperties": False,
            },
            func=search_my_mistakes,
            risk=Risk.SAFE,
        )
    )
    registry.register(
        Tool(
            name=SEARCH_KNOWLEDGE_CARDS,
            description=(
                "按关键词检索已发布且经作者确认的公共知识卡（标题、摘要、知识点）。"
                "用于查找可引用的公共学习依据；结果只是参考，不是形式化证明。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索关键词（知识点、课程或方法名）",
                        "maxLength": 80,
                    },
                    "limit": {
                        "type": "integer",
                        "description": "最多返回条数（1-5）",
                        "minimum": 1,
                        "maximum": 5,
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            func=search_knowledge_cards,
            risk=Risk.SAFE,
        )
    )
    registry.register(
        Tool(
            name=GET_WEEKLY_QUESTION,
            description="按题目 ID 读取已发布周题的标题、正文与截止时间。仅在需要核对题目原文时调用。",
            parameters={
                "type": "object",
                "properties": {
                    "question_id": {
                        "type": "integer",
                        "description": "周题 ID",
                        "minimum": 1,
                    }
                },
                "required": ["question_id"],
                "additionalProperties": False,
            },
            func=get_weekly_question,
            risk=Risk.SAFE,
        )
    )
    return registry
