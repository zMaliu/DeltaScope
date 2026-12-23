from typing import Any, Dict, List, Optional, Tuple

from app.core.database import Database
from app.core.errors import ApiError
from app.modules.interactive_study import repository as repo
from app.modules.interactive_study.schemas import (
    StudySessionCreateRequest,
    StudySessionFinishRequest,
    StudyStepRequest,
)
from app.modules.knowledge_commons.public import KnowledgeCommonsPublicApi
from app.modules.learning_archive.public import LearningArchivePublicApi
from app.modules.learning_content.public import LearningContentPublicApi
from app.modules.supermath_ai.public import SuperMathAiPublicApi
from app.modules.weekly_practice.public import WeeklyPracticePublicApi

PHASES = ("understand", "solve", "verify")
NEXT_PHASE = {"understand": "solve", "solve": "verify"}
VERDICTS = {"correct", "partial", "incorrect", "stuck", "unclear"}
ACTIONS = {"continue", "advance", "finish"}


def _text(value: Any, limit: int = 8000) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


class InteractiveStudyService:
    """Three-phase guided study using the shared AI orchestrator and personal mistake bank."""

    def __init__(
        self,
        db: Optional[Database] = None,
        ai: Optional[SuperMathAiPublicApi] = None,
        archive: Optional[LearningArchivePublicApi] = None,
        content: Optional[LearningContentPublicApi] = None,
        weekly: Optional[WeeklyPracticePublicApi] = None,
        knowledge: Optional[KnowledgeCommonsPublicApi] = None,
    ) -> None:
        self._db = db
        self._ai = ai
        self._archive = archive
        self._content = content
        self._weekly = weekly
        self._knowledge = knowledge

    def _deps(self) -> Tuple[Database, SuperMathAiPublicApi, LearningContentPublicApi]:
        if self._db is None or self._ai is None or self._content is None:
            raise ApiError("交互研习服务尚未装配完成", status_code=503, code=503)
        return self._db, self._ai, self._content

    @staticmethod
    def _evidence_mistake(item: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "type": "personal_mistake",
            "id": int(item["id"]),
            "title": item["error_tag"],
            "error_tag": item["error_tag"],
            "knowledge_point": item.get("knowledge_point") or "",
            "knowledge_point_id": item.get("knowledge_point_id"),
            "occurrence_count": int(item.get("occurrence_count") or 1),
            "confirmation_status": item.get("confirmation_status") or "pending",
            "confidence": item.get("confidence") or "medium",
            "snippet": _text(item.get("error_detail"), 240),
        }

    def _gather_context(
        self, user_id: int, node: Dict[str, Any], question: Optional[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], str]:
        mistakes: List[Dict[str, Any]] = []
        cards: List[Dict[str, Any]] = []
        if self._archive is not None:
            mistakes = self._archive.retrieve_mistakes(
                user_id, int(node["id"]), str(node.get("name") or ""), limit=6
            )
        if self._knowledge is not None:
            cards = self._knowledge.search_published_cards(str(node.get("name") or ""), 3)
            if not cards and node.get("course"):
                cards = self._knowledge.search_published_cards(str(node["course"]), 3)
        evidence: List[Dict[str, Any]] = [self._evidence_mistake(item) for item in mistakes]
        for card in cards:
            evidence.append(
                {
                    "type": "knowledge_card",
                    "id": int(card["id"]),
                    "title": card["title"],
                    "knowledge_point": card.get("knowledge_point") or "",
                    "version": int(card.get("version") or 1),
                    "reason": "作者已确认的公共知识卡",
                }
            )
        if question:
            evidence.append(
                {"type": "weekly_question", "id": int(question["id"]), "title": question["title"]}
            )
        lines: List[str] = []
        if mistakes:
            lines.append("个人错题库真实检索结果（仅当前学生本人；pending/low 只能作不确定线索）：")
            for item in mistakes:
                lines.append(
                    f"- 错题#{item['id']}｜错因：{item['error_tag']}｜知识点：{item.get('knowledge_point') or '待归类'}"
                    f"｜出现 {int(item.get('occurrence_count') or 1)} 次｜{item.get('confirmation_status') or 'pending'}"
                    f"｜模型置信度 {item.get('confidence') or 'medium'}｜说明：{_text(item.get('error_detail'), 300)}"
                )
        else:
            lines.append("个人错题库：未检索到与当前知识点匹配的记录。")
        if cards:
            lines.append("已发布且作者确认的公共知识卡（仅作参考，不是形式化证明）：")
            for card in cards:
                lines.append(
                    f"- 知识卡#{card['id']}《{card['title']}》｜知识点：{card.get('knowledge_point') or '未标注'}"
                    f"｜摘要：{_text(card.get('summary'), 300)}"
                )
        else:
            lines.append("已发布公共知识卡：无可引用的匹配记录。")
        if question:
            lines.append(
                f"关联周题#{question['id']}《{question['title']}》：{_text(question.get('content'), 1500)}"
            )
        return evidence, "\n".join(lines)

    @staticmethod
    def _rule_text(
        session: Dict[str, Any],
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
            f"主题：{session['topic']}；课程：{session.get('course') or '未指定'}；当前阶段：{phase}；"
            f"本轮动作：{mode}；学生此前有效尝试次数：{attempts}。\n"
            "阶段规则：understand 只澄清条件、目标、概念与常见误区，请学生复述或尝试小问题；"
            "solve 只评价学生当前这一步，正确可建议推进，部分/错误/卡住时给针对性追问或提示；"
            "verify 请学生完成最后一步或总结，核对证据与适用范围，可建议结束。\n"
            "提示分级：1=追问核心概念，2=概念提示，3=局部示范或相似例子，4=完整讲解。"
            f"本轮允许的最高提示层级是 {allowed_hint}，绝不能超过；只有 {solution_allowed} 为 true 且允许层级为 4 时才可给完整解答。"
            "在未满两次有效尝试且学生未明确请求完整讲解时，只给局部引导，不直接展示完整答案链。\n"
            "不要声称经过 Lean 形式化验证、已证明、教师批改或已掌握；所有反馈是 AI 生成候选内容（未验证）。\n"
            "仅可依据下面列出的真实检索依据；引用个人错因或知识卡时注明是依据，pending/low 仅作不确定线索。\n"
            f"【真实检索依据】\n{evidence_text}\n"
            "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
            '{"message":"给学生的反馈或引导问题","verdict":"correct|partial|incorrect|stuck|unclear|",'
            '"next_action":"continue|advance|finish","mistake_tag":"若存在错误填简短错因，否则空字符串",'
            '"mistake_detail":"错误说明（可选）","knowledge_point":"关联知识点（可选）",'
            '"confidence":"low|medium|high","hint_level":1到4或0}。'
            "next_action 仅在学生当前阶段明确达成时用 advance；只有 verify 阶段学生已完成最终验证时才用 finish。"
        )

    @staticmethod
    def _normalize_ai(data: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
        verdict = _text(data.get("verdict"), 16).lower()
        if verdict not in VERDICTS:
            verdict = ""
        next_action = _text(data.get("next_action"), 16).lower()
        if next_action not in ACTIONS:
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

    def _question_context(self, session: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not session.get("question_id") or self._weekly is None:
            return None
        question = self._weekly.get_question_by_id(int(session["question_id"]))
        return question

    def _node_for_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        _, _, content = self._deps()
        node = content.get_knowledge_node(int(session["knowledge_point_id"]))
        if not node:
            raise ValueError("知识点不存在")
        return node

    def _generate_opening(
        self, user_id: int, session: Dict[str, Any], node: Dict[str, Any]
    ) -> Dict[str, Any]:
        db, ai, _ = self._deps()
        question = self._question_context(session)
        evidence, evidence_text = self._gather_context(user_id, node, question)
        system_prompt = (
            self._rule_text(session, evidence_text, "understand", 0, 2, False, "opening")
            + "\n这是会话开场：请用一两段话联系当前知识点与真实学情，提出一个具体的理解问题或澄清任务，"
            "帮助学生确认已知、目标与常见误区。不要直接给出完整解答。"
        )
        user_prompt = (
            f"请为知识点「{node['name']}」开启交互研习。知识点说明：{node.get('description') or '无'}。"
            + ("若个人错题库显示反复错点，请先设计一个针对该错因的前置问题。" if evidence else "")
        )
        result = ai.run_task(
            user_id,
            scene="interactive_study",
            task_type="guide",
            source_type="study_session",
            source_id=int(session["id"]),
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=f"opening:{session['topic']}",
        )
        data = _as_dict(result.get("data"))
        message = _text(data.get("message"), 8000) or _text(result.get("content"), 8000)
        meta: Dict[str, Any] = {"evidence": evidence, "mode": "opening"}
        with db.transaction() as conn:
            step_id = repo.insert_step(
                conn,
                int(session["id"]),
                user_id,
                "ai",
                "opening",
                message,
                next_action="continue",
                meta=meta,
            )
        return {
            "step_id": step_id,
            "message": message,
            "verification_status": "AI_GENERATED",
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "latency_ms": int(result["latency_ms"]),
            "evidence": evidence,
        }

    def create_session(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        db, _, content = self._deps()
        request = StudySessionCreateRequest(**payload)
        node = content.get_knowledge_node(request.knowledge_point_id)
        if not node:
            raise ValueError("知识点不存在")
        question = None
        if request.question_id:
            if self._weekly is None:
                raise ValueError("周题上下文暂不可用")
            question = self._weekly.get_question_by_id(request.question_id)
            if not question or question.get("status") != "published":
                raise ValueError("关联题目不存在或暂不可用")
        with db.transaction() as conn:
            session_id = repo.create_session(
                conn,
                user_id,
                request.knowledge_point_id,
                request.question_id,
                str(node["name"]),
                str(node.get("course") or ""),
            )
        with db.connection() as conn:
            session = repo.get_session(conn, session_id, user_id)
        if not session:
            raise ValueError("研习会话创建失败")
        opening = self._generate_opening(user_id, session, node)
        return {
            "session_id": session_id,
            "phase": "understand",
            "topic": str(node["name"]),
            "opening": opening,
        }

    def retry_opening(self, user_id: int, session_id: int) -> Dict[str, Any]:
        db, _, _ = self._deps()
        with db.connection() as conn:
            session = repo.get_session(conn, session_id, user_id)
            steps = repo.list_steps(conn, session_id) if session else []
        if not session:
            raise ValueError("研习会话不存在")
        if session["status"] != "active":
            raise ValueError("研习会话已结束")
        opening = next((step for step in steps if step["kind"] == "opening"), None)
        if opening:
            return {
                "session_id": session_id,
                "phase": session["phase"],
                "topic": session["topic"],
                "opening": {
                    "step_id": int(opening["id"]),
                    "message": opening["content"],
                    "verification_status": "AI_GENERATED",
                    "evidence": (opening.get("meta") or {}).get("evidence", []),
                },
            }
        node = self._node_for_session(session)
        return {
            "session_id": session_id,
            "phase": session["phase"],
            "topic": session["topic"],
            "opening": self._generate_opening(user_id, session, node),
        }

    def list_sessions(self, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        db, _, _ = self._deps()
        with db.connection() as conn:
            return repo.list_sessions(conn, user_id, max(1, min(int(limit), 50)))

    def _session_view(self, session: Dict[str, Any], steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        attempts = sum(1 for step in steps if step["role"] == "student" and step["kind"] == "attempt")
        evidence: List[Dict[str, Any]] = []
        for step in reversed(steps):
            meta = _as_dict(step.get("meta"))
            if step["role"] == "ai" and isinstance(meta.get("evidence"), list):
                evidence = _as_list(meta.get("evidence"))
                break
        return {
            "session_id": int(session["id"]),
            "knowledge_point_id": int(session["knowledge_point_id"]),
            "topic": session["topic"],
            "course": session.get("course") or "",
            "phase": session["phase"],
            "status": session["status"],
            "steps": steps,
            "summary": session.get("summary"),
            "evidence": evidence,
            "recommendations": session.get("recommendations") or [],
            "attempts": attempts,
            "can_request_full_solution": attempts >= 2,
            "created_at": session.get("created_at"),
            "updated_at": session.get("updated_at"),
            "finished_at": session.get("finished_at"),
        }

    def get_session(self, user_id: int, session_id: int) -> Dict[str, Any]:
        db, _, _ = self._deps()
        with db.connection() as conn:
            session = repo.get_session(conn, session_id, user_id)
            if not session:
                raise ValueError("研习会话不存在")
            steps = repo.list_steps(conn, session_id)
        return self._session_view(session, steps)

    def _insert_student_step(
        self,
        db: Database,
        session: Dict[str, Any],
        user_id: int,
        kind: str,
        content: str,
        image_urls: Optional[List[str]] = None,
    ) -> None:
        with db.transaction() as conn:
            repo.insert_step(
                conn,
                int(session["id"]),
                user_id,
                "student",
                kind,
                content,
                image_urls=image_urls,
                next_action="continue",
                verification_status="UNVERIFIED_NOT_APPLICABLE",
            )

    @staticmethod
    def _mistake_view(row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": int(row["id"]),
            "title": row.get("title") or "",
            "error_tag": row.get("error_tag") or "",
            "error_detail": row.get("error_detail") or "",
            "knowledge_point": row.get("knowledge_point") or "",
            "knowledge_point_id": row.get("knowledge_point_id"),
            "confidence": row.get("confidence") or "medium",
            "confirmation_status": row.get("confirmation_status") or "pending",
            "occurrence_count": int(row.get("occurrence_count") or 1),
            "verification_status": row.get("verification_status") or "AI_GENERATED",
        }

    def submit_step(self, user_id: int, session_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        db, ai, _ = self._deps()
        request = StudyStepRequest(**payload)
        with db.connection() as conn:
            session = repo.get_session(conn, session_id, user_id)
            if not session:
                raise ValueError("研习会话不存在")
            if session["status"] != "active":
                raise ValueError("研习会话已结束")
            last_content = repo.get_last_student_content(conn, session_id)
        phase = str(session["phase"])
        node = self._node_for_session(session)
        question = self._question_context(session)
        evidence, evidence_text = self._gather_context(user_id, node, question)

        if request.action == "attempt":
            if not request.content:
                raise ValueError("当前交互研习仅支持文字或公式步骤，图片 OCR 尚未接入")
            self._insert_student_step(db, session, user_id, "attempt", request.content, request.image_urls)
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
            solution_allowed = attempts >= 2 or request.request_full_solution
            allowed_hint = 4 if solution_allowed else 3
            system_prompt = self._rule_text(
                session, evidence_text, phase, attempts, allowed_hint, solution_allowed, "evaluate_attempt"
            )
            current_extra = (
                "请只评价学生最新这一步：给出 verdict（correct/partial/incorrect/stuck/unclear），"
                "若错误或卡住给出简短 mistake_tag 与下一步引导；除非允许完整讲解且确有必要，否则不要直接展示完整答案链。"
            )
            user_prompt = (
                f"学生当前步骤：\n{request.content}\n\n请评估这一步并给出下一步引导。\n{current_extra}"
            )
            task_type = "guide"
            kind = "feedback"
            student_content = request.content
        elif request.action == "hint":
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
                max_hint = repo.max_hint_level(conn, session_id)
            solution_allowed = attempts >= 2 or request.request_full_solution
            next_level = 4 if request.request_full_solution else min(max(max_hint + 1, 1), 4)
            if next_level == 4 and not solution_allowed:
                next_level = 3
            self._insert_student_step(
                db, session, user_id, "hint_request", request.content or "请给我一个提示", request.image_urls
            )
            system_prompt = self._rule_text(
                session, evidence_text, phase, attempts, next_level, solution_allowed, "tiered_hint"
            )
            focus = request.content or last_content or "请老师先帮我理清概念。"
            user_prompt = f"学生当前或最近步骤：\n{focus}\n\n请给出第 {next_level} 级提示。" + (
                "学生已满足完整讲解条件，可在前几级仍不足时给完整讲解。"
                if next_level == 4
                else "本轮不可给完整讲解；请给不超过该层级的提示并继续追问。"
            )
            task_type = "hint"
            kind = "hint"
            student_content = focus
        else:
            if phase not in NEXT_PHASE:
                raise ValueError("当前阶段不能继续推进；请完成最终验证并结束研习")
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
            target_phase = NEXT_PHASE[phase]
            message = request.content or "我已理解当前阶段，继续下一步。"
            self._insert_student_step(db, session, user_id, "advance", message)
            system_prompt = self._rule_text(
                session, evidence_text, phase, attempts, 3, attempts >= 2, "phase_transition"
            )
            user_prompt = (
                f"学生确认已理解当前阶段，准备从 {phase} 进入 {target_phase}。"
                "请用一两句话确认，并给出新阶段的首个引导问题；不要直接给出完整解答。"
            )
            task_type = "guide"
            kind = "transition"
            student_content = message
            next_level = 0

        result = ai.run_task(
            user_id,
            scene="interactive_study",
            task_type=task_type,
            source_type="study_session",
            source_id=session_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=student_content,
        )
        raw_data = _as_dict(result.get("data"))
        normal = self._normalize_ai(raw_data, result.get("content") or "")
        if not normal["message"]:
            raise ApiError("AI 返回内容为空，请重试", status_code=502, code=502)

        new_phase = phase
        response_next = "continue"
        hint_level = 0
        if request.action == "attempt":
            if phase == "understand" and normal["next_action"] == "advance":
                new_phase = "solve"
                response_next = "advance"
            elif phase == "solve" and normal["next_action"] in {"advance", "finish"}:
                new_phase = "verify"
                response_next = "advance"
            elif phase == "verify" and normal["next_action"] == "finish":
                response_next = "finish"
        elif request.action == "hint":
            hint_level = max(1, min(normal["hint_level"] or next_level, next_level))
            kind = "hint"
        else:
            new_phase = target_phase
            response_next = "continue"
            normal["next_action"] = "advance"

        meta = {
            "evidence": evidence,
            "attempts": attempts,
            "full_solution_allowed": attempts >= 2 or request.request_full_solution,
            "ai_suggested_action": normal["next_action"],
        }
        mistakes: List[Dict[str, Any]] = []
        with db.transaction() as conn:
            if new_phase != phase:
                repo.update_session_phase(conn, session_id, new_phase)
            repo.insert_step(
                conn,
                session_id,
                user_id,
                "ai",
                kind,
                normal["message"],
                hint_level=hint_level,
                verdict=normal["verdict"] if request.action == "attempt" else "",
                next_action=response_next,
                meta=meta,
            )
        if (
            request.action == "attempt"
            and normal["verdict"] in {"incorrect", "partial", "stuck"}
            and normal["mistake_tag"]
            and self._archive is not None
        ):
            archived = self._archive.save_mistakes(
                user_id,
                source_scene="interactive_study",
                source_type="study_session",
                source_id=session_id,
                ai_task_id=int(result["task_id"]),
                title=f"交互研习：{session['topic']}",
                knowledge_point_fallback=str(node.get("name") or ""),
                question_snapshot=str(node.get("description") or "")
                or (question["title"] if question else ""),
                student_step=request.content,
                items=[
                    {
                        "tag": normal["mistake_tag"],
                        "knowledge_point": normal["knowledge_point"] or node.get("name") or "",
                        "detail": normal["mistake_detail"] or normal["message"][:1500],
                        "confidence": normal["confidence"],
                    }
                ],
            )
            mistakes = [self._mistake_view(row) for row in archived]
        return {
            "session_id": session_id,
            "phase": new_phase,
            "status": "active",
            "feedback": normal["message"],
            "verification_status": "AI_GENERATED",
            "next_action": response_next,
            "hint_level": hint_level,
            "verdict": normal["verdict"] if request.action == "attempt" else "",
            "evidence": evidence,
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "mistakes": mistakes,
            "can_request_full_solution": attempts >= 2,
            "attempts": attempts,
        }

    def finish_session(self, user_id: int, session_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        db, ai, _ = self._deps()
        request = StudySessionFinishRequest(**payload)
        with db.connection() as conn:
            session = repo.get_session(conn, session_id, user_id)
            steps = repo.list_steps(conn, session_id) if session else []
        if not session:
            raise ValueError("研习会话不存在")
        if session["status"] != "active":
            return {
                "session_id": session_id,
                "status": session["status"],
                "summary": session.get("summary"),
                "recommendations": session.get("recommendations") or [],
                "verification_status": (
                    "AI_GENERATED" if session.get("summary") and session["status"] == "completed" else None
                ),
                "evidence": [],
            }
        if request.aborted or not request.confirm or session["phase"] != "verify":
            summary = "本次研习未完成全部验证阶段，记录为中止；已完成的步骤已保留，不代表已经掌握。"
            with db.transaction() as conn:
                repo.finish_session(conn, session_id, "aborted", summary, [])
            return {
                "session_id": session_id,
                "status": "aborted",
                "summary": summary,
                "verification_status": None,
                "recommendations": [],
                "evidence": [],
            }
        node = self._node_for_session(session)
        question = self._question_context(session)
        evidence, evidence_text = self._gather_context(user_id, node, question)
        attempts = sum(1 for step in steps if step["role"] == "student" and step["kind"] == "attempt")
        transcript_lines: List[str] = []
        for step in steps[-40:]:
            label = "学生" if step["role"] == "student" else "SuperMath AI"
            transcript_lines.append(f"{label}[{step['kind']}]：{_text(step['content'], 600)}")
        system_prompt = (
            "你是观微元 SuperMath AI 的研习总结助手。请基于真实会话步骤和检索依据总结本次研习。"
            "只陈述有证据支撑的进展，不把完成会话说成已经完全掌握，不虚构 Lean/教师验证。"
            "指出仍可能存在的错因（区分已确认与待确认），并给出下一步再练建议。"
            "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
            '{"summary":"本次研习总结","strengths":["有证据的进展"],"focus":["仍需巩固的点"],'
            '"next_steps":["下一步具体行动"]}。'
        )
        user_prompt = (
            f"研习主题：{session['topic']}；已完成阶段：verify；有效尝试次数：{attempts}。\n"
            f"【真实检索依据】\n{evidence_text}\n\n【会话记录】\n" + "\n".join(transcript_lines)
        )
        result = ai.run_task(
            user_id,
            scene="interactive_study",
            task_type="summary",
            source_type="study_session",
            source_id=session_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=f"summary:{session['topic']}",
        )
        data = _as_dict(result.get("data"))
        summary = _text(data.get("summary"), 5000) or _text(result.get("content"), 5000)
        strengths = [_text(item, 300) for item in _as_list(data.get("strengths")) if _text(item, 300)]
        focus = [_text(item, 300) for item in _as_list(data.get("focus")) if _text(item, 300)]
        next_steps = [_text(item, 300) for item in _as_list(data.get("next_steps")) if _text(item, 300)]
        summary_parts = [summary]
        if strengths:
            summary_parts.append("已经看到的进展：\n" + "\n".join("• " + item for item in strengths))
        if focus:
            summary_parts.append("仍需巩固：\n" + "\n".join("• " + item for item in focus))
        full_summary = "\n\n".join(part for part in summary_parts if part)
        recommendations: List[Dict[str, Any]] = []
        for item in evidence:
            if item.get("type") == "knowledge_card":
                recommendations.append(
                    {
                        "type": "knowledge_card",
                        "id": item["id"],
                        "title": item["title"],
                        "reason": "作者已确认的公共知识卡，可对照复习",
                    }
                )
        for item in evidence:
            if item.get("type") == "personal_mistake" and int(item.get("occurrence_count") or 1) >= 2:
                recommendations.append(
                    {
                        "type": "mistake",
                        "id": item["id"],
                        "title": item["error_tag"],
                        "reason": f"个人错题库中已出现 {item['occurrence_count']} 次，建议优先再练",
                        "knowledge_point_id": item.get("knowledge_point_id"),
                    }
                )
        for text_item in next_steps[:3]:
            recommendations.append(
                {
                    "type": "next_step",
                    "id": None,
                    "title": text_item,
                    "reason": "以下一步由 AI 建议，请结合自身情况判断",
                }
            )
        with db.transaction() as conn:
            repo.insert_step(
                conn,
                session_id,
                user_id,
                "ai",
                "summary",
                full_summary,
                next_action="finish",
                meta={"evidence": evidence, "attempts": attempts},
            )
            repo.finish_session(conn, session_id, "completed", full_summary, recommendations)
        return {
            "session_id": session_id,
            "status": "completed",
            "summary": full_summary,
            "verification_status": "AI_GENERATED",
            "recommendations": recommendations,
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "evidence": evidence,
        }
