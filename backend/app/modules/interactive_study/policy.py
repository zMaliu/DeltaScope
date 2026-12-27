from typing import Any, Dict, List, Tuple

PHASES = ("understand", "solve", "verify")
NEXT_PHASE = {"understand": "solve", "solve": "verify"}


def attempt_allowance(attempts: int, request_full_solution: bool) -> Tuple[int, bool]:
    solution_allowed = attempts >= 2 or request_full_solution
    return (4 if solution_allowed else 3), solution_allowed


def hint_allowance(attempts: int, max_hint: int, request_full_solution: bool) -> Tuple[int, bool]:
    solution_allowed = attempts >= 2 or request_full_solution
    next_level = 4 if request_full_solution else min(max(max_hint + 1, 1), 4)
    if next_level == 4 and not solution_allowed:
        next_level = 3
    return next_level, solution_allowed


def clamp_hint_level(ai_hint_level: int, next_level: int) -> int:
    return max(1, min(ai_hint_level or next_level, next_level))


def _step_counts(steps: List[Dict[str, Any]]) -> Tuple[int, int]:
    attempts = sum(1 for step in steps if step.get("role") == "student" and step.get("kind") == "attempt")
    advances = sum(1 for step in steps if step.get("role") == "student" and step.get("kind") == "advance")
    return attempts, advances


def advance_block_reason(steps: List[Dict[str, Any]]) -> str:
    """Code-enforced gate: every student advance must be backed by a newer attempt step."""
    attempts, advances = _step_counts(steps)
    if attempts <= advances:
        return "请先提交一次当前阶段的作答，再确认进入下一阶段"
    return ""


def finish_block_reason(steps: List[Dict[str, Any]]) -> str:
    """Code-enforced gate: completing a session requires an attempt after the last advance."""
    attempts, advances = _step_counts(steps)
    if attempts <= advances:
        return "请先完成一次验证阶段的作答，再结束研习"
    return ""


def phase_after_attempt(phase: str, ai_next_action: str, verdict: str = "correct") -> Tuple[str, str, bool]:
    """Return (new_phase, response_next, phase_changed).

    The model's next_action is only a suggestion: phase movement is honored only
    when the same reply judged the student's step as correct.
    """
    if verdict != "correct":
        return phase, "continue", False
    if phase == "understand" and ai_next_action == "advance":
        return "solve", "advance", True
    if phase == "solve" and ai_next_action in {"advance", "finish"}:
        return "verify", "advance", True
    if phase == "verify" and ai_next_action == "finish":
        return phase, "finish", False
    return phase, "continue", False


def mistake_item(normal: Dict[str, object], node: Dict[str, object], fallback: str = "") -> Dict[str, str]:
    return {
        "tag": str(normal.get("mistake_tag") or ""),
        "knowledge_point": str(normal.get("knowledge_point") or node.get("name") or fallback),
        "detail": str(normal.get("mistake_detail") or str(normal.get("message") or "")[:1500]),
        "confidence": str(normal.get("confidence") or "medium"),
    }
