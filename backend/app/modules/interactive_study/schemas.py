from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, root_validator, validator


class StudySessionCreateRequest(BaseModel):
    knowledge_point_id: int = Field(gt=0)
    question_id: Optional[int] = Field(default=None, gt=0)


class StudySessionCreatedResponse(BaseModel):
    session_id: int
    phase: str = "understand"
    topic: str = ""
    opening: Optional[Dict[str, Any]] = None


class StudyStepRequest(BaseModel):
    content: str = Field(default="", max_length=5000)
    image_urls: List[str] = Field(default_factory=list, max_length=9)
    action: Literal["attempt", "hint", "advance"] = "attempt"
    request_full_solution: bool = False

    @validator("content")
    def strip_step(cls, value: str) -> str:
        return (value or "").strip()

    @root_validator
    def require_content_for_attempt(cls, values):
        if values.get("action", "attempt") == "attempt":
            if not ((values.get("content") or "").strip() or values.get("image_urls")):
                raise ValueError("步骤内容不能为空")
        return values


class StudyStepResponse(BaseModel):
    session_id: int
    phase: str
    status: str = "active"
    feedback: str
    verification_status: str = "AI_GENERATED"
    next_action: str = "continue"
    hint_level: int = 0
    verdict: str = ""
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    task_id: Optional[int] = None
    provider_source: str = ""
    model: str = ""
    mistakes: List[Dict[str, Any]] = Field(default_factory=list)
    can_request_full_solution: bool = False
    attempts: int = 0


class StudySessionResponse(BaseModel):
    session_id: int
    knowledge_point_id: int
    topic: str = ""
    course: str = ""
    phase: str
    status: str
    steps: List[Dict[str, Any]] = Field(default_factory=list)
    summary: Optional[str] = None
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    attempts: int = 0
    can_request_full_solution: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class StudySessionFinishRequest(BaseModel):
    confirm: bool = True
    aborted: bool = False


class StudySessionFinishedResponse(BaseModel):
    session_id: int
    status: str
    summary: Optional[str] = None
    verification_status: Optional[str] = None
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    task_id: Optional[int] = None
    provider_source: str = ""
    model: str = ""
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
