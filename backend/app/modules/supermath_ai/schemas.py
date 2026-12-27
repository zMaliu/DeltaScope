from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, validator


class AiProviderUpdateRequest(BaseModel):
    base_url: str = Field(min_length=1, max_length=512)
    api_key: str = Field(default="", max_length=512)
    model: str = Field(min_length=1, max_length=128)
    enabled: bool = True

    @validator("base_url", "model")
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("不能为空")
        return cleaned

    @validator("api_key")
    def strip_api_key(cls, value: str) -> str:
        return value.strip()


class AiProviderStatusResponse(BaseModel):
    effective_source: Literal["user", "official", "none"]
    user_configured: bool
    user_enabled: bool
    base_url: str = ""
    model: str = ""
    api_key_masked: str = ""
    updated_at: Optional[datetime] = None
    official_available: bool
    official_model: str = ""
    policy: str = "user_first_then_official"


class AiProviderTestResponse(BaseModel):
    ok: bool
    provider_source: Literal["user", "official"]
    model: str
    latency_ms: int
    reply_preview: str


class AiChatRequest(BaseModel):
    scene: Literal[
        "general",
        "home_guidance",
        "weekly_practice",
        "knowledge_commons",
        "interactive_study",
        "learning_archive",
    ] = "general"
    task_type: Literal["chat", "explain", "hint", "retrieve", "organize", "verify"] = "chat"
    prompt: str = Field(min_length=1, max_length=8000)
    knowledge_point_id: Optional[int] = Field(default=None, gt=0)
    question_id: Optional[int] = Field(default=None, gt=0)
    source_id: Optional[int] = Field(default=None, gt=0)

    @validator("prompt")
    def strip_prompt(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("提问内容不能为空")
        return cleaned


class AiChatResponse(BaseModel):
    content: str
    provider_source: Literal["user", "official"]
    model: str
    verification_status: str = "AI_GENERATED"
    evidence: List[Any] = Field(default_factory=list)
    latency_ms: int
    tool_trace: List[Dict[str, Any]] = Field(default_factory=list)


class AiOverviewResponse(BaseModel):
    provider: Dict[str, Any]
    weekly: Dict[str, Any]
    mistakes: List[Dict[str, Any]]
    sessions: List[Dict[str, Any]]
    cards: List[Dict[str, Any]]
    stats: Dict[str, int]
