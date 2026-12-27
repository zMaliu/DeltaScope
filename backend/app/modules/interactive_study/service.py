from typing import Any, Dict, List, Optional, Tuple

from app.core.database import Database
from app.core.errors import ApiError
from app.modules.interactive_study import repository as repo
from app.modules.interactive_study.context import gather_context
from app.modules.interactive_study.policy import (
    NEXT_PHASE,
    advance_block_reason,
    attempt_allowance,
    clamp_hint_level,
    finish_block_reason,
    hint_allowance,
    mistake_item,
    phase_after_attempt,
)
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


def _text(value: Any, limit: int = 8000) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


class InteractiveStudyService:
    """Three-phase guided study use cases.

    Conversation state/persistence lives here; retrieval evidence is assembled in
    context.py; hint/phase rules are pure functions in policy.py; prompt templates,
    provider calls and output validation belong to SuperMath AI via its public API.
    """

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

    def _question_context(self, session: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not session.get("question_id") or self._weekly is None:
            return None
        return self._weekly.get_question_by_id(int(session["question_id"]))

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
        evidence, evidence_text = gather_context(user_id, node, question, self._archive, self._knowledge)
        result = ai.run_study_turn(
            user_id,
            session_id=int(session["id"]),
            mode="opening",
            topic=str(session["topic"]),
            course=str(session.get("course") or ""),
            phase="understand",
            attempts=0,
            allowed_hint=2,
            solution_allowed=False,
            evidence=evidence,
            evidence_text=evidence_text,
            node_name=str(node["name"]),
            node_description=str(node.get("description") or ""),
        )
        evidence = list(result.get("evidence") or evidence)
        normal = result["result"]
        message = _text(normal.get("message"), 8000)
        if not message:
            raise ApiError("AI 返回内容为空，请重试", status_code=502, code=502)
        with db.transaction() as conn:
            step_id = repo.insert_step(
                conn,
                int(session["id"]),
                user_id,
                "ai",
                "opening",
                message,
                next_action="continue",
                meta={"evidence": evidence, "mode": "opening"},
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

    def get_overview_snapshot(self, user_id: int, limit: int = 3) -> Dict[str, Any]:
        db, _, _ = self._deps()
        with db.connection() as conn:
            sessions = repo.list_sessions(conn, user_id, max(1, min(int(limit), 10)))
            completed = repo.count_completed_sessions(conn, user_id)
        items = [
            {
                "id": int(row["id"]),
                "topic": row["topic"],
                "phase": row["phase"],
                "status": row["status"],
                "summary": row.get("summary"),
                "updated_at": row.get("updated_at"),
                "created_at": row.get("created_at"),
                "finished_at": row.get("finished_at"),
            }
            for row in sessions
        ]
        return {"sessions": items, "stats": {"completed": completed}}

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

    def _run_ai_turn(
        self,
        *,
        user_id: int,
        session: Dict[str, Any],
        mode: str,
        phase: str,
        attempts: int,
        allowed_hint: int,
        solution_allowed: bool,
        evidence: List[Dict[str, Any]],
        evidence_text: str,
        focus: str = "",
        target_phase: str = "",
    ) -> Dict[str, Any]:
        _, ai, _ = self._deps()
        return ai.run_study_turn(
            user_id,
            session_id=int(session["id"]),
            mode=mode,
            topic=str(session["topic"]),
            course=str(session.get("course") or ""),
            phase=phase,
            attempts=attempts,
            allowed_hint=allowed_hint,
            solution_allowed=solution_allowed,
            evidence=evidence,
            evidence_text=evidence_text,
            focus=focus,
            target_phase=target_phase,
        )

    def submit_step(self, user_id: int, session_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        db, _, _ = self._deps()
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
        evidence, evidence_text = gather_context(user_id, node, question, self._archive, self._knowledge)

        if request.action == "attempt":
            if not request.content:
                raise ValueError("当前交互研习仅支持文字或公式步骤，图片 OCR 尚未接入")
            self._insert_student_step(db, session, user_id, "attempt", request.content, request.image_urls)
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
            allowed_hint, solution_allowed = attempt_allowance(attempts, request.request_full_solution)
            result = self._run_ai_turn(
                user_id=user_id,
                session=session,
                mode="evaluate_attempt",
                phase=phase,
                attempts=attempts,
                allowed_hint=allowed_hint,
                solution_allowed=solution_allowed,
                evidence=evidence,
                evidence_text=evidence_text,
                focus=request.content,
            )
            kind = "feedback"
        elif request.action == "hint":
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
                max_hint = repo.max_hint_level(conn, session_id)
            next_level, solution_allowed = hint_allowance(attempts, max_hint, request.request_full_solution)
            self._insert_student_step(
                db, session, user_id, "hint_request", request.content or "请给我一个提示", request.image_urls
            )
            focus = request.content or last_content or "请老师先帮我理清概念。"
            result = self._run_ai_turn(
                user_id=user_id,
                session=session,
                mode="tiered_hint",
                phase=phase,
                attempts=attempts,
                allowed_hint=next_level,
                solution_allowed=solution_allowed,
                evidence=evidence,
                evidence_text=evidence_text,
                focus=focus,
            )
            kind = "hint"
        else:
            if phase not in NEXT_PHASE:
                raise ValueError("当前阶段不能继续推进；请完成最终验证并结束研习")
            with db.connection() as conn:
                attempts = repo.count_attempts(conn, session_id)
                steps = repo.list_steps(conn, session_id)
            blocked = advance_block_reason(steps)
            if blocked:
                raise ValueError(blocked)
            target_phase = NEXT_PHASE[phase]
            message = request.content or "我已理解当前阶段，继续下一步。"
            self._insert_student_step(db, session, user_id, "advance", message)
            result = self._run_ai_turn(
                user_id=user_id,
                session=session,
                mode="phase_transition",
                phase=phase,
                attempts=attempts,
                allowed_hint=3,
                solution_allowed=attempts >= 2,
                evidence=evidence,
                evidence_text=evidence_text,
                focus=message,
                target_phase=target_phase,
            )
            kind = "transition"

        evidence = list(result.get("evidence") or evidence)
        normal = result["result"]
        if not normal.get("message"):
            raise ApiError("AI 返回内容为空，请重试", status_code=502, code=502)
        new_phase = phase
        response_next = "continue"
        hint_level = 0
        if request.action == "attempt":
            new_phase, response_next, _ = phase_after_attempt(
                phase, str(normal.get("next_action") or "continue"), str(normal.get("verdict") or "")
            )
        elif request.action == "hint":
            hint_level = clamp_hint_level(int(normal.get("hint_level") or 0), next_level)
        else:
            new_phase = target_phase
            response_next = "continue"
            normal["next_action"] = "advance"

        meta = {
            "evidence": evidence,
            "attempts": attempts,
            "full_solution_allowed": attempts >= 2 or request.request_full_solution,
            "ai_suggested_action": normal.get("next_action") or "continue",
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
                verdict=str(normal.get("verdict") or "") if request.action == "attempt" else "",
                next_action=response_next,
                meta=meta,
            )
        if (
            request.action == "attempt"
            and normal.get("verdict") in {"incorrect", "partial", "stuck"}
            and normal.get("mistake_tag")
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
                items=[mistake_item(normal, node, str(node.get("name") or ""))],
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
            "verdict": str(normal.get("verdict") or "") if request.action == "attempt" else "",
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
        blocked = finish_block_reason(steps)
        if blocked:
            raise ValueError(blocked)
        node = self._node_for_session(session)
        question = self._question_context(session)
        evidence, evidence_text = gather_context(user_id, node, question, self._archive, self._knowledge)
        attempts = sum(1 for step in steps if step["role"] == "student" and step["kind"] == "attempt")
        transcript_lines: List[str] = []
        for step in steps[-40:]:
            label = "学生" if step["role"] == "student" else "SuperMath AI"
            transcript_lines.append(f"{label}[{step['kind']}]：{_text(step['content'], 600)}")
        result = ai.summarize_study_session(
            user_id,
            session_id=session_id,
            topic=str(session["topic"]),
            attempts=attempts,
            evidence=evidence,
            evidence_text=evidence_text,
            transcript="\n".join(transcript_lines),
        )
        evidence = list(result.get("evidence") or evidence)
        normal = result["result"]
        summary = _text(normal.get("summary"), 5000)
        strengths = [item for item in _as_list(normal.get("strengths")) if _text(item, 300)]
        focus = [item for item in _as_list(normal.get("focus")) if _text(item, 300)]
        next_steps = [item for item in _as_list(normal.get("next_steps")) if _text(item, 300)]
        summary_parts = [summary]
        if strengths:
            summary_parts.append(
                "已经看到的进展：\n" + "\n".join("• " + _text(item, 300) for item in strengths)
            )
        if focus:
            summary_parts.append("仍需巩固：\n" + "\n".join("• " + _text(item, 300) for item in focus))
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
                    "title": _text(text_item, 300),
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
