"""Context budget helpers for SuperMath AI's bounded tool loop.

Borrowed from NamiAgent's context.py: truncate long tool results first, then
clear older tool results when the prompt grows past a soft limit. The hard
limit stops the loop instead of sending an unbounded request upstream.
"""

from typing import Any, Dict, List

MAX_TOOL_CHARS = 3000
KEEP_RECENT_TOOL_RESULTS = 3
SOFT_TOKEN_LIMIT = 12000
HARD_TOKEN_LIMIT = 20000
PLACEHOLDER = "[旧工具结果已清理，如需要请重新调用工具]"
KEEP_PREFIXES = ("[skill]",)


def truncate_tool_result(text: str, limit: int = MAX_TOOL_CHARS) -> str:
    """Keep the head and tail of an oversized tool result, marking what was omitted."""
    value = text or ""
    if limit <= 0 or len(value) <= limit:
        return value
    half = max(1, limit // 2)
    omitted = max(0, len(value) - 2 * half)
    return f"{value[:half]}\n...[中间省略 {omitted} 字符]...\n{value[-half:]}"


def clear_old_tool_results(messages: List[Dict[str, Any]], keep: int = KEEP_RECENT_TOOL_RESULTS) -> int:
    """Replace all but the most recent tool results with a placeholder; returns how many changed."""
    indexes = [
        index
        for index, message in enumerate(messages)
        if message.get("role") == "tool"
        and isinstance(message.get("content"), str)
        and not message["content"].startswith(KEEP_PREFIXES)
    ]
    old = indexes[:-keep] if keep > 0 else indexes
    cleared = 0
    for index in old:
        if messages[index]["content"] != PLACEHOLDER:
            messages[index]["content"] = PLACEHOLDER
            cleared += 1
    return cleared


def estimate_tokens(messages: List[Dict[str, Any]]) -> int:
    """Cheap heuristic used only when the provider does not report prompt_tokens."""
    chars = 0
    for message in messages:
        content = message.get("content")
        if isinstance(content, str):
            chars += len(content)
        tool_calls = message.get("tool_calls")
        if tool_calls:
            chars += len(str(tool_calls))
    return max(1, chars // 2 + 8 * len(messages))
