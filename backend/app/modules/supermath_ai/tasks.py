"""Prompt templates and output normalizers owned by SuperMath AI.

Business modules submit structured context and receive normalized task output;
they never build LLM prompts or parse provider JSON themselves.
"""

from typing import Any, Dict, List, Optional, Tuple

PROMPT_VERSION = "v2"
TOOL_GUIDANCE = (
    "若系统提供了只读检索工具且已有依据不足，可以按需调用；工具返回内容是真实检索依据，"
    "引用时注明来源，未检索到的内容不得编造，也不能把工具结果说成形式化验证或教师结论。"
)


def _text(value: Any, limit: int = 4000) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _string_list(value: Any, limit: int = 12, item_limit: int = 64) -> List[str]:
    cleaned: List[str] = []
    for item in _as_list(value):
        text = _text(item, item_limit)
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= limit:
            break
    return cleaned


# ---------- Weekly practice tasks ----------
def weekly_hint_messages(question: Dict[str, Any], current_step: str) -> Tuple[str, str]:
    system_prompt = (
        "你是观微元 SuperMath AI 的周题精练引导助手。当前在作业截止前，只能提供题意澄清、"
        "概念提示、下一步追问或步骤自洽性反馈；严禁直接给出最终答案、完整数值结果或可直接照抄的完整解答链。"
        "若学生索要答案，改为给出一个可自行推进的问题。不要声称已形式化验证或已检索个人档案。"
        "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
        '{"title":"提示主题","hint":"引导性提示","next_question":"交给学生的下一步问题"}。' + TOOL_GUIDANCE
    )
    step_text = current_step or "学生尚未提交具体步骤，请先引导其识别已知条件与目标。"
    user_prompt = (
        f"题目：{question['title']}\n题目正文：{question['content']}\n"
        f"学生当前步骤：{step_text}\n请给出不泄露最终答案的下一步引导。"
    )
    return system_prompt, user_prompt


def normalize_weekly_hint(data: Dict[str, Any], raw_content: str) -> Dict[str, str]:
    data = _as_dict(data)
    return {
        "title": _text(data.get("title"), 128) or "SuperMath AI 提示",
        "hint": _text(data.get("hint"), 4000) or _text(raw_content, 4000),
        "next_question": _text(data.get("next_question"), 1000) or "你打算如何验证这一步？",
    }


def weekly_review_messages(
    *,
    question_title: str,
    question_content: str,
    answer_text: str,
    knowledge_points: List[str],
    graded: bool,
    score: Optional[str],
    max_score: Optional[str],
    teacher_comment: Optional[str],
) -> Tuple[str, str]:
    teacher_context = (
        f"教师评分 {score} / {max_score}；教师评语：{teacher_comment or '无'}"
        if graded
        else "教师尚未批改；以下分析仅为 AI 候选复盘，不替代教师评分。"
    )
    system_prompt = (
        "你是观微元 SuperMath AI 的周题复盘助手。学生已提交作答，请对照题目逐步骤诊断，"
        "说明做得好的地方、可能的错误或缺失条件，并归纳可复练的错因。"
        "只能依据给出的文字步骤，不得声称识别了未提供的图片或捏造学生没写的内容；"
        "所有判断都是 AI 候选分析，不是形式化证明或教师结论。"
        "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
        '{"summary":"整体反馈","steps":[{"step":"学生关键步骤","assessment":"correct|partial|wrong|unclear","comment":"依据与建议"}],'
        '"mistakes":[{"tag":"简短错因标签","knowledge_point":"知识点","detail":"错误说明","confidence":"low|medium|high"}],"next_step":"下一步行动"}。'
        "若没有明确错误，mistakes 返回空数组；不确定的判断用 unclear 或 low 置信度。" + TOOL_GUIDANCE
    )
    kp_line = "、".join(knowledge_points) if knowledge_points else "无预设词表，请使用简洁规范的知识点名称"
    user_prompt = (
        f"题目：{question_title}\n题目正文：{question_content}\n"
        f"教师反馈：{teacher_context}\n可选知识点词表：{kp_line}\n"
        f"学生本次提交的文字步骤：\n{answer_text}\n"
        "请复盘这份已提交的作答。"
    )
    return system_prompt, user_prompt


def normalize_weekly_review(data: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
    data = _as_dict(data)
    summary = _text(data.get("summary"), 2000) or "AI 已完成本次复盘，请结合教师反馈逐项核对。"
    steps: List[Dict[str, str]] = []
    for index, item in enumerate(_as_list(data.get("steps"))):
        if not isinstance(item, dict):
            continue
        assessment = _text(item.get("assessment"), 16).lower()
        if assessment not in {"correct", "partial", "wrong", "unclear"}:
            assessment = "unclear"
        steps.append(
            {
                "index": str(index + 1),
                "step": _text(item.get("step"), 500) or f"步骤 {index + 1}",
                "assessment": assessment,
                "comment": _text(item.get("comment"), 1000),
            }
        )
    mistakes: List[Dict[str, str]] = []
    for item in _as_list(data.get("mistakes")):
        if not isinstance(item, dict):
            continue
        tag = _text(item.get("tag"), 128)
        if not tag:
            continue
        confidence = _text(item.get("confidence"), 16).lower()
        if confidence not in {"low", "medium", "high"}:
            confidence = "medium"
        mistakes.append(
            {
                "tag": tag,
                "knowledge_point": _text(item.get("knowledge_point"), 128) or "待归类",
                "detail": _text(item.get("detail"), 1500),
                "confidence": confidence,
            }
        )
    return {
        "summary": summary,
        "steps": steps,
        "mistakes": mistakes,
        "next_step": _text(data.get("next_step"), 1500)
        or "对照教师评语重做关键步骤，并到交互研习完成一次再练。",
        "raw_fallback": "" if data else raw_content[:4000],
    }


# ---------- Knowledge commons: organize knowledge card ----------
def knowledge_card_messages(
    *,
    post_id: int,
    post_title: str,
    post_channel: str,
    post_course: str,
    post_content: str,
    replies: List[Dict[str, Any]],
    knowledge_points: List[str],
) -> Tuple[str, str]:
    reply_lines = (
        "\n".join(f"回复#{item['id']}：{item['content']}" for item in replies) or "暂无回复，仅基于原帖整理。"
    )
    system_prompt = (
        "你是观微元 SuperMath AI 的智库共研整理助手。把学生讨论整理为可复用但尚未确认的知识卡草稿。"
        "只能提炼给定帖子与回复中的内容，不编造推导或补充未出现的结论；区分共识与未解决的分歧。"
        "卡片正文使用清晰的小标题或步骤，保留前提条件和易错点。内容无论多正确都只是 AI 整理，"
        "不得声称经过 Lean 形式化验证、教师审核或作者确认。"
        "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
        '{"title":"4到128字标题","summary":"一句话摘要","content":"结构化正文","knowledge_point":"主要知识点",'
        '"course":"课程","tags":["标签"],"keywords":["用于检索相似帖的关键词"]}。' + TOOL_GUIDANCE
    )
    user_prompt = (
        f"帖子#{post_id}｜标题：{post_title}｜频道：{post_channel}｜课程：{post_course or '未填写'}\n"
        f"原帖正文：\n{post_content}\n\n讨论回复：\n{reply_lines}\n\n"
        f"知识点词表：{'、'.join(knowledge_points) or '无'}\n请整理为知识卡草稿。"
    )
    return system_prompt, user_prompt


def normalize_knowledge_card(
    data: Dict[str, Any], raw_content: str, *, post_title: str, post_content: str, post_course: str
) -> Dict[str, Any]:
    data = _as_dict(data)
    content = _text(data.get("content"), 20000) or _text(raw_content, 20000)
    if not content:
        content = post_content
    title = _text(data.get("title"), 128) or post_title[:128]
    if len(title) < 4:
        title = (title + " · 知识卡")[:128]
    summary = _text(data.get("summary"), 500) or content.replace("\n", " ")[:160]
    knowledge_point = _text(data.get("knowledge_point"), 128) or "待归类"
    course = _text(data.get("course"), 64) or post_course[:64]
    return {
        "fields": {
            "title": title,
            "summary": summary,
            "content": content[:20000],
            "course": course,
            "knowledge_point": knowledge_point,
            "tags": _string_list(data.get("tags"), 10),
        },
        "keywords": _string_list(data.get("keywords"), 8),
    }


# ---------- Interactive study tasks ----------
STUDY_VERDICTS = {"correct", "partial", "incorrect", "stuck", "unclear"}
STUDY_ACTIONS = {"continue", "advance", "finish"}


def study_rule_text(
    *,
    topic: str,
    course: str,
    evidence_text: str,
    phase: str,
    attempts: int,
    allowed_hint: int,
    solution_allowed: bool,
    mode: str,
) -> str:
    return (
        "你是观微元 DeltaScope 的 SuperMath AI 交互研习导师。请围绕当前知识点逐步引导，"
        "以学生当前作答为依据，不能代替学生完成关键思考，也不能编造检索依据。\n"
        f"主题：{topic}；课程：{course or '未指定'}；当前阶段：{phase}；"
        f"本轮动作：{mode}；学生此前有效尝试次数：{attempts}。\n"
        "阶段规则：understand 只澄清条件、目标、概念与常见误区，请学生复述或尝试小问题；"
        "solve 只评价学生当前这一步，正确可建议推进，部分/错误/卡住时给针对性追问或提示；"
        "verify 请学生完成最后一步或总结，核对证据与适用范围，可建议结束。\n"
        "提示分级：1=追问核心概念，2=概念提示，3=局部示范或相似例子，4=完整讲解。"
        f"本轮允许的最高提示层级是 {allowed_hint}，绝不能超过；只有 {solution_allowed} 为 true 且允许层级为 4 时才可给完整解答。"
        "在未满两次有效尝试且学生未明确请求完整讲解时，只给局部引导，不直接展示完整答案链。\n"
        "不要声称经过 Lean 形式化验证、已证明、教师批改或已掌握；所有反馈是 AI 生成候选内容（未验证）。\n"
        "仅可依据下面列出的真实检索依据；引用个人错因或知识卡时注明是依据，pending/low 仅作不确定线索。\n"
        + TOOL_GUIDANCE
        + "\n"
        f"【真实检索依据】\n{evidence_text}\n"
        "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
        '{"message":"给学生的反馈或引导问题","verdict":"correct|partial|incorrect|stuck|unclear|",'
        '"next_action":"continue|advance|finish","mistake_tag":"若存在错误填简短错因，否则空字符串",'
        '"mistake_detail":"错误说明（可选）","knowledge_point":"关联知识点（可选）",'
        '"confidence":"low|medium|high","hint_level":1到4或0}。'
        "next_action 仅在学生当前阶段明确达成时用 advance；只有 verify 阶段学生已完成最终验证时才用 finish。"
    )


def study_turn_messages(
    *,
    mode: str,
    topic: str,
    course: str,
    phase: str,
    attempts: int,
    allowed_hint: int,
    solution_allowed: bool,
    evidence_text: str,
    node_name: str = "",
    node_description: str = "",
    focus: str = "",
    target_phase: str = "",
) -> Tuple[str, str]:
    system_prompt = study_rule_text(
        topic=topic,
        course=course,
        evidence_text=evidence_text,
        phase=phase,
        attempts=attempts,
        allowed_hint=allowed_hint,
        solution_allowed=solution_allowed,
        mode=mode,
    )
    if mode == "opening":
        system_prompt += (
            "\n这是会话开场：请用一两段话联系当前知识点与真实学情，提出一个具体的理解问题或澄清任务，"
            "帮助学生确认已知、目标与常见误区。不要直接给出完整解答。"
        )
        user_prompt = f"请为知识点「{node_name}」开启交互研习。知识点说明：{node_description or '无'}。" + (
            "若个人错题库显示反复错点，请先设计一个针对该错因的前置问题。" if evidence_text else ""
        )
    elif mode == "evaluate_attempt":
        user_prompt = (
            f"学生当前步骤：\n{focus}\n\n请评估这一步并给出下一步引导。\n"
            "请只评价学生最新这一步：给出 verdict（correct/partial/incorrect/stuck/unclear），"
            "若错误或卡住给出简短 mistake_tag 与下一步引导；除非允许完整讲解且确有必要，否则不要直接展示完整答案链。"
        )
    elif mode == "tiered_hint":
        user_prompt = f"学生当前或最近步骤：\n{focus}\n\n请给出第 {allowed_hint} 级提示。" + (
            "学生已满足完整讲解条件，可在前几级仍不足时给完整讲解。"
            if allowed_hint == 4
            else "本轮不可给完整讲解；请给不超过该层级的提示并继续追问。"
        )
    elif mode == "phase_transition":
        user_prompt = (
            f"学生确认已理解当前阶段，准备从 {phase} 进入 {target_phase}。"
            "请用一两句话确认，并给出新阶段的首个引导问题；不要直接给出完整解答。"
        )
    else:
        raise ValueError("未知的研习引导模式")
    return system_prompt, user_prompt


def normalize_study_turn(data: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
    data = _as_dict(data)
    verdict = _text(data.get("verdict"), 16).lower()
    if verdict not in STUDY_VERDICTS:
        verdict = ""
    next_action = _text(data.get("next_action"), 16).lower()
    if next_action not in STUDY_ACTIONS:
        next_action = "continue"
    confidence = _text(data.get("confidence"), 16).lower()
    if confidence not in {"low", "medium", "high"}:
        confidence = "medium"
    try:
        hint_level = int(data.get("hint_level") or 0)
    except (TypeError, ValueError):
        hint_level = 0
    hint_level = max(0, min(hint_level, 4))
    return {
        "message": _text(data.get("message"), 8000) or _text(raw_content, 8000),
        "verdict": verdict,
        "next_action": next_action,
        "mistake_tag": _text(data.get("mistake_tag"), 128),
        "mistake_detail": _text(data.get("mistake_detail"), 1500),
        "knowledge_point": _text(data.get("knowledge_point"), 128),
        "confidence": confidence,
        "hint_level": hint_level,
    }


def study_summary_messages(
    *, topic: str, attempts: int, evidence_text: str, transcript: str
) -> Tuple[str, str]:
    system_prompt = (
        "你是观微元 SuperMath AI 的研习总结助手。请基于真实会话步骤和检索依据总结本次研习。"
        "只陈述有证据支撑的进展，不把完成会话说成已经完全掌握，不虚构 Lean/教师验证。"
        "指出仍可能存在的错因（区分已确认与待确认），并给出下一步再练建议。"
        + TOOL_GUIDANCE
        + "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
        '{"summary":"本次研习总结","strengths":["有证据的进展"],"focus":["仍需巩固的点"],'
        '"next_steps":["下一步具体行动"]}。'
    )
    user_prompt = (
        f"研习主题：{topic}；已完成阶段：verify；有效尝试次数：{attempts}。\n"
        f"【真实检索依据】\n{evidence_text}\n\n【会话记录】\n{transcript}"
    )
    return system_prompt, user_prompt


def normalize_study_summary(data: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
    data = _as_dict(data)
    return {
        "summary": _text(data.get("summary"), 5000) or _text(raw_content, 5000),
        "strengths": [_text(item, 300) for item in _as_list(data.get("strengths")) if _text(item, 300)],
        "focus": [_text(item, 300) for item in _as_list(data.get("focus")) if _text(item, 300)],
        "next_steps": [_text(item, 300) for item in _as_list(data.get("next_steps")) if _text(item, 300)],
    }
