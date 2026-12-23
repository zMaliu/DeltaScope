from typing import Any, Dict, List, Optional

from app.core.config import Settings
from app.core.database import Database
from app.core.errors import ApiError
from app.modules.supermath_ai import repository as repo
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
    "retrieve": "说明需要检索哪些依据（当前未接入 RAG，必须如实说明没有检索到个人记录）。",
    "organize": "把给定内容整理为结构化草稿，明确标注为 AI 整理、待确认，不冒充作者或教师结论。",
    "verify": "仅给出可检查的候选步骤与检查建议（当前未接入 Lean，不得声称已形式化验真）。",
}


def _mask_key_hint(hint: str) -> str:
    return ("••••" + hint) if hint else "••••"


class SuperMathAiService:
    """SuperMath AI API 驱动入口。

    本迭代实现 AI Provider 配置（用户 API 优先、官方 API 兜底）与 OpenAI 兼容 Chat 调用；
    完整任务编排、OCR/RAG/Lean 路由、验证状态管理、学习记忆回写等仍按产品模块文档分阶段落地。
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
        config = self._resolve_provider(user_id)
        messages = [
            {"role": "system", "content": self._build_system_prompt(request)},
            {"role": "user", "content": request.prompt.strip()},
        ]
        content, latency_ms = self._call_provider(config, messages)
        return {
            "content": content,
            "provider_source": config.source,
            "model": config.model,
            "verification_status": "AI_GENERATED",
            "evidence": [],
            "latency_ms": latency_ms,
        }
