import json
import re
import time
from typing import Any, Dict, List, Optional

from app.core.config import Settings
from app.core.database import Database
from app.core.errors import ApiError
from app.modules.supermath_ai import repository as repo
from app.modules.supermath_ai import tasks
from app.modules.supermath_ai.client import (
    OpenAICompatibleClient,
    ProviderConfig,
    UpstreamError,
    UpstreamTimeoutError,
    normalize_base_url,
)
from app.modules.supermath_ai.crypto import decrypt_secret, encrypt_secret
from app.modules.supermath_ai.schemas import AiChatRequest, AiProviderUpdateRequest

SCENE_LABELS = {
    "general": "通用学习提问",
    "home_guidance": "首页学习引导",
    "weekly_practice": "周题精练",
    "knowledge_commons": "智库共研",
    "interactive_study": "交互研习",
    "learning_archive": "学习档案",
}
TASK_RULES = {
    "chat": "回答学生的学习问题，先说明思路与关键步骤，信息不足时先追问。",
    "explain": "给出候选讲解与推导步骤，指出前提、易错点和需要核对的地方。",
    "hint": "只给出当前步骤的追问或提示，不直接给出最终答案或完整解答链。",
    "retrieve": "说明需要检索哪些依据，并仅使用上下文中真实提供的个人记录。",
    "organize": "把给定内容整理为结构化草稿，明确标注为 AI 整理、待确认，不冒充作者或教师结论。",
    "verify": "仅给出可检查的候选步骤与检查建议（当前未接入 Lean，不得声称已形式化验真）。",
    "review": "对照题目复盘学生已提交的步骤，给出可追溯的反馈与错因候选。",
    "guide": "根据当前阶段、学生步骤与真实检索依据，给出下一步引导。",
    "summary": "总结本次研习的证据、仍待确认的错因与下一步建议，不夸大掌握程度。",
}


def _mask_key_hint(hint: str) -> str:
    return ("••••" + hint) if hint else "••••"


def parse_json_object(content: str) -> Dict[str, Any]:
    """Parse a JSON object from strict JSON or a single fenced model response."""
    cleaned = (content or "").strip()
    candidates: List[str] = [cleaned]
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        candidates.insert(0, fenced.group(1).strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start >= 0 and end > start:
        candidates.append(cleaned[start : end + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (TypeError, ValueError):
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ApiError("AI 返回格式异常，请重试", status_code=502, code=502)


class SuperMathAiService:
    """SuperMath AI 调度中枢：用户/官方 Provider + 结构化任务编排 + 审计。

    未接入 Lean/OCR：所有模型输出保持 AI_GENERATED，只使用服务端真实提供的证据。
    """

    def __init__(
        self,
        db: Database,
        settings: Settings,
        client: Optional[OpenAICompatibleClient] = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._client = client or OpenAICompatibleClient(
            timeout_seconds=settings.ai_request_timeout,
            allow_private_base_url=settings.ai_allow_private_base_url,
            trusted_hosts=tuple(sorted(settings.ai_trusted_hosts)),
        )
        self._secret = settings.ai_settings_secret or settings.token_secret

    @property
    def _official_available(self) -> bool:
        return bool(self._settings.ai_official_api_key.strip() and self._settings.ai_official_model.strip())

    def _official_config(self) -> ProviderConfig:
        return ProviderConfig(
            source="official",
            base_url=self._settings.ai_official_base_url.strip() or "https://api.openai.com/v1",
            api_key=self._settings.ai_official_api_key.strip(),
            model=self._settings.ai_official_model.strip(),
        )

    def _get_row(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_user_ai_setting(conn, user_id)

    def _decrypt_row(self, row: Optional[Dict[str, Any]]) -> Optional[str]:
        if not row or not row.get("api_key_encrypted"):
            return None
        try:
            return decrypt_secret(self._secret, str(row["api_key_encrypted"]))
        except ValueError:
            return None

    def get_provider_status(self, user_id: int) -> Dict[str, Any]:
        row = self._get_row(user_id)
        configured = bool(row and row.get("api_key_encrypted"))
        enabled = bool(row and int(row.get("enabled") or 0) == 1)
        user_key = self._decrypt_row(row) if enabled else None
        official = self._official_available
        if user_key:
            effective = "user"
        elif official:
            effective = "official"
        else:
            effective = "none"
        return {
            "effective_source": effective,
            "user_configured": configured,
            "user_enabled": enabled,
            "base_url": str(row.get("base_url", "")) if row else "",
            "model": str(row.get("model", "")) if row else "",
            "api_key_masked": _mask_key_hint(str(row.get("api_key_hint") or "")) if row else "",
            "updated_at": row.get("updated_at") if row else None,
            "official_available": official,
            "official_model": self._settings.ai_official_model.strip() if official else "",
            "policy": "user_first_then_official",
        }

    def save_user_provider(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = AiProviderUpdateRequest(**payload)
        base_url = normalize_base_url(request.base_url, self._settings.ai_allow_private_base_url)
        model = request.model.strip()
        if not model:
            raise ValueError("模型名称不能为空")
        api_key = request.api_key.strip()
        with self._db.transaction() as conn:
            existing = repo.get_user_ai_setting(conn, user_id)
            if api_key:
                encrypted = encrypt_secret(self._secret, api_key)
                hint = api_key[-4:] if len(api_key) > 8 else ""
            elif existing and existing.get("api_key_encrypted"):
                if self._decrypt_row(existing) is None:
                    raise ValueError("已保存的 API Key 无法读取，请重新填写 API Key")
                encrypted = str(existing["api_key_encrypted"])
                hint = str(existing.get("api_key_hint") or "")
            else:
                raise ValueError("请填写 API Key")
            repo.upsert_user_ai_setting(
                conn, user_id, base_url, encrypted, hint, model, bool(request.enabled)
            )
        return self.get_provider_status(user_id)

    def delete_user_provider(self, user_id: int) -> Dict[str, Any]:
        with self._db.transaction() as conn:
            repo.delete_user_ai_setting(conn, user_id)
        return self.get_provider_status(user_id)

    def _resolve_provider(self, user_id: int) -> ProviderConfig:
        row = self._get_row(user_id)
        if row and int(row.get("enabled") or 0) == 1:
            user_key = self._decrypt_row(row)
            if user_key:
                return ProviderConfig(
                    source="user",
                    base_url=str(row["base_url"]),
                    api_key=user_key,
                    model=str(row["model"]),
                )
        if self._official_available:
            return self._official_config()
        raise ApiError(
            "未配置可用的 AI API：请先填写个人 API 配置，或由管理员配置官方 API", status_code=503, code=503
        )

    def _call_provider(
        self, config: ProviderConfig, messages: List[Dict[str, str]], max_tokens: Optional[int] = None
    ) -> tuple:
        try:
            return self._client.chat(config, messages, max_tokens=max_tokens)
        except UpstreamTimeoutError as exc:
            raise ApiError("AI 服务连接超时，请稍后重试", status_code=504, code=504) from exc
        except UpstreamError as exc:
            raise ApiError(f"AI 服务调用失败：{exc}", status_code=502, code=502) from exc

    def _write_task(
        self,
        user_id: int,
        *,
        scene: str,
        task_type: str,
        source_type: str,
        source_id: Optional[int],
        provider_source: str,
        model: str,
        status: str,
        request_excerpt: str,
        output_text: Optional[str] = None,
        output_json: Optional[Dict[str, Any]] = None,
        evidence: Optional[List[Dict[str, Any]]] = None,
        error_message: str = "",
        latency_ms: int = 0,
    ) -> int:
        with self._db.transaction() as conn:
            return repo.insert_ai_task(
                conn,
                user_id,
                scene,
                task_type,
                source_type,
                source_id,
                provider_source,
                model,
                "v1",
                status,
                "AI_GENERATED",
                request_excerpt[:2000],
                output_text,
                output_json,
                evidence or [],
                error_message,
                latency_ms,
            )

    def test_provider(self, user_id: int) -> Dict[str, Any]:
        config = self._resolve_provider(user_id)
        messages = [
            {"role": "system", "content": "你是连通性测试助手。"},
            {"role": "user", "content": "请只回复：OK"},
        ]
        content, latency_ms = self._call_provider(config, messages, max_tokens=16)
        return {
            "ok": True,
            "provider_source": config.source,
            "model": config.model,
            "latency_ms": latency_ms,
            "reply_preview": content[:80],
        }

    @staticmethod
    def _build_system_prompt(req: AiChatRequest) -> str:
        parts = [
            "你是观微元 DeltaScope 的 SuperMath AI 学习助手，面向高校数学及相关理工课程学习。",
            f"当前场景：{SCENE_LABELS[req.scene]}；任务类型：{req.task_type}。",
            TASK_RULES[req.task_type],
            "回答应循序引导、步骤清晰、指出前提与易错点，鼓励学生自己完成关键思考。",
            "你的输出均为 AI 生成候选内容，验证状态为 AI_GENERATED（未验证）；不得声称已经过 Lean 形式化验证、RAG 检索或教师批改，除非系统明确提供了相应结果。",
        ]
        context = []
        if req.knowledge_point_id:
            context.append(f"知识点ID={req.knowledge_point_id}")
        if req.question_id:
            context.append(f"题目ID={req.question_id}")
        if req.source_id:
            context.append(f"来源对象ID={req.source_id}")
        if context:
            parts.append("上下文标识：" + "，".join(context) + "（仅作标识，不代表已检索到相关记录）。")
        return "\n".join(parts)

    def chat(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = AiChatRequest(**payload)
        started = time.monotonic()
        config: Optional[ProviderConfig] = None
        try:
            config = self._resolve_provider(user_id)
            messages = [
                {"role": "system", "content": self._build_system_prompt(request)},
                {"role": "user", "content": request.prompt.strip()},
            ]
            content, latency_ms = self._call_provider(config, messages)
        except ApiError as exc:
            self._write_task(
                user_id,
                scene=request.scene,
                task_type=request.task_type,
                source_type="chat",
                source_id=request.source_id,
                provider_source=config.source if config else "",
                model=config.model if config else "",
                status="failed",
                request_excerpt=request.prompt,
                error_message=exc.message,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            raise
        self._write_task(
            user_id,
            scene=request.scene,
            task_type=request.task_type,
            source_type="chat",
            source_id=request.source_id,
            provider_source=config.source,
            model=config.model,
            status="succeeded",
            request_excerpt=request.prompt,
            output_text=content,
            latency_ms=latency_ms,
        )
        return {
            "content": content,
            "provider_source": config.source,
            "model": config.model,
            "verification_status": "AI_GENERATED",
            "evidence": [],
            "latency_ms": latency_ms,
        }

    def run_task(
        self,
        user_id: int,
        *,
        scene: str,
        task_type: str,
        source_type: str = "",
        source_id: Optional[int] = None,
        system_prompt: str,
        user_prompt: str,
        expects_json: bool = True,
        evidence: Optional[List[Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
        request_excerpt: Optional[str] = None,
    ) -> Dict[str, Any]:
        started = time.monotonic()
        excerpt = request_excerpt if request_excerpt is not None else user_prompt
        config: Optional[ProviderConfig] = None
        try:
            config = self._resolve_provider(user_id)
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            content, latency_ms = self._call_provider(config, messages, max_tokens=max_tokens)
            parsed = parse_json_object(content) if expects_json else None
        except ApiError as exc:
            self._write_task(
                user_id,
                scene=scene,
                task_type=task_type,
                source_type=source_type,
                source_id=source_id,
                provider_source=config.source if config else "",
                model=config.model if config else "",
                status="failed",
                request_excerpt=excerpt,
                evidence=evidence,
                error_message=exc.message,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            raise
        task_id = self._write_task(
            user_id,
            scene=scene,
            task_type=task_type,
            source_type=source_type,
            source_id=source_id,
            provider_source=config.source,
            model=config.model,
            status="succeeded",
            request_excerpt=excerpt,
            output_text=content,
            output_json=parsed,
            evidence=evidence,
            latency_ms=latency_ms,
        )
        return {
            "ok": True,
            "data": parsed,
            "content": content,
            "provider_source": config.source,
            "model": config.model,
            "latency_ms": latency_ms,
            "task_id": task_id,
            "verification_status": "AI_GENERATED",
            "evidence": evidence or [],
        }

    def get_latest_task(
        self, user_id: int, scene: str, task_type: str, source_type: str, source_id: Optional[int]
    ) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_latest_ai_task(conn, user_id, scene, task_type, source_type, source_id)

    @staticmethod
    def _task_view(task: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not task:
            return None
        return {
            "id": int(task["id"]),
            "provider_source": task.get("provider_source") or "",
            "model": task.get("model") or "",
            "verification_status": task.get("verification_status") or "AI_GENERATED",
            "latency_ms": int(task.get("latency_ms") or 0),
            "evidence": task.get("evidence") or [],
            "created_at": task.get("created_at"),
        }

    def weekly_hint(
        self,
        user_id: int,
        *,
        question_id: int,
        question_title: str,
        question_content: str,
        current_step: str,
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        system_prompt, user_prompt = tasks.weekly_hint_messages(
            {"title": question_title, "content": question_content}, current_step
        )
        result = self.run_task(
            user_id,
            scene="weekly_practice",
            task_type="hint",
            source_type="weekly_question",
            source_id=question_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=current_step,
        )
        normalized = tasks.normalize_weekly_hint(result.get("data") or {}, result.get("content") or "")
        return {
            **normalized,
            "verification_status": "AI_GENERATED",
            "provider_source": result["provider_source"],
            "model": result["model"],
            "task_id": int(result["task_id"]),
            "evidence": evidence,
        }

    def get_latest_weekly_review(self, user_id: int, submission_id: int) -> Optional[Dict[str, Any]]:
        task = self.get_latest_task(user_id, "weekly_practice", "review", "weekly_submission", submission_id)
        if not task:
            return None
        review = tasks.normalize_weekly_review(task.get("output_json") or {}, task.get("output_text") or "")
        return {"review": review, "task": self._task_view(task)}

    def generate_weekly_review(
        self,
        user_id: int,
        *,
        submission_id: int,
        question_title: str,
        question_content: str,
        answer_text: str,
        knowledge_points: List[str],
        graded: bool,
        score: Optional[str] = None,
        max_score: Optional[str] = None,
        teacher_comment: Optional[str] = None,
        evidence: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        system_prompt, user_prompt = tasks.weekly_review_messages(
            question_title=question_title,
            question_content=question_content,
            answer_text=answer_text,
            knowledge_points=knowledge_points,
            graded=graded,
            score=score,
            max_score=max_score,
            teacher_comment=teacher_comment,
        )
        result = self.run_task(
            user_id,
            scene="weekly_practice",
            task_type="review",
            source_type="weekly_submission",
            source_id=submission_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence or [],
            request_excerpt=answer_text,
        )
        review = tasks.normalize_weekly_review(result.get("data") or {}, result.get("content") or "")
        task_view = {
            "id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "verification_status": "AI_GENERATED",
            "latency_ms": int(result["latency_ms"]),
            "evidence": evidence or [],
            "created_at": None,
        }
        return {"review": review, "task": task_view}

    def organize_knowledge_card(
        self,
        user_id: int,
        *,
        post_id: int,
        post: Dict[str, Any],
        replies: List[Dict[str, Any]],
        knowledge_points: List[str],
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        system_prompt, user_prompt = tasks.knowledge_card_messages(
            post_id=post_id,
            post_title=str(post.get("title") or ""),
            post_channel=str(post.get("channel") or ""),
            post_course=str(post.get("course") or ""),
            post_content=str(post.get("content") or ""),
            replies=replies,
            knowledge_points=knowledge_points,
        )
        result = self.run_task(
            user_id,
            scene="knowledge_commons",
            task_type="organize",
            source_type="forum_post",
            source_id=post_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=str(post.get("title") or ""),
        )
        normalized = tasks.normalize_knowledge_card(
            result.get("data") or {},
            result.get("content") or "",
            post_title=str(post.get("title") or ""),
            post_content=str(post.get("content") or ""),
            post_course=str(post.get("course") or ""),
        )
        return {
            "fields": normalized["fields"],
            "keywords": normalized["keywords"],
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "latency_ms": int(result["latency_ms"]),
        }

    def run_study_turn(
        self,
        user_id: int,
        *,
        session_id: int,
        mode: str,
        topic: str,
        course: str,
        phase: str,
        attempts: int,
        allowed_hint: int,
        solution_allowed: bool,
        evidence: List[Dict[str, Any]],
        evidence_text: str,
        node_name: str = "",
        node_description: str = "",
        focus: str = "",
        target_phase: str = "",
    ) -> Dict[str, Any]:
        system_prompt, user_prompt = tasks.study_turn_messages(
            mode=mode,
            topic=topic,
            course=course,
            phase=phase,
            attempts=attempts,
            allowed_hint=allowed_hint,
            solution_allowed=solution_allowed,
            evidence_text=evidence_text,
            node_name=node_name,
            node_description=node_description,
            focus=focus,
            target_phase=target_phase,
        )
        task_type = "hint" if mode == "tiered_hint" else "guide"
        result = self.run_task(
            user_id,
            scene="interactive_study",
            task_type=task_type,
            source_type="study_session",
            source_id=session_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=focus or f"{mode}:{topic}",
        )
        normalized = tasks.normalize_study_turn(result.get("data") or {}, result.get("content") or "")
        return {
            "result": normalized,
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "latency_ms": int(result["latency_ms"]),
        }

    def summarize_study_session(
        self,
        user_id: int,
        *,
        session_id: int,
        topic: str,
        attempts: int,
        evidence: List[Dict[str, Any]],
        evidence_text: str,
        transcript: str,
    ) -> Dict[str, Any]:
        system_prompt, user_prompt = tasks.study_summary_messages(
            topic=topic, attempts=attempts, evidence_text=evidence_text, transcript=transcript
        )
        result = self.run_task(
            user_id,
            scene="interactive_study",
            task_type="summary",
            source_type="study_session",
            source_id=session_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=f"summary:{topic}",
        )
        normalized = tasks.normalize_study_summary(result.get("data") or {}, result.get("content") or "")
        return {
            "result": normalized,
            "task_id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "latency_ms": int(result["latency_ms"]),
        }
