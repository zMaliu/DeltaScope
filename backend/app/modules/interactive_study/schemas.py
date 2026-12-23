from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, root_validator


class StudySessionCreateRequest(BaseModel):
    knowledge_point_id: int = Field(gt=0)
    question_id: Optional[int] = Field(default=None, gt=0)


class StudySessionCreatedResponse(BaseModel):
    session_id: int
    phase: str = "understand"


class StudyStepRequest(BaseModel):
    content: str = Field(default="", max_length=5000)
    image_urls: List[str] = Field(default_factory=list, max_length=9)

    @root_validator
    def require_content_or_images(cls, values):
        if not ((values.get("content") or "").strip() or values.get("image_urls")):
            raise ValueError("步骤内容不能为空")
        return values


class StudyStepResponse(BaseModel):
    session_id: int
    phase: str
    feedback: str
    verification_status: str
    next_action: str = "continue"


class StudySessionResponse(BaseModel):
    session_id: int
    knowledge_point_id: int
    phase: str
    status: str
    steps: List[Dict[str, Any]] = Field(default_factory=list)


class StudySessionFinishRequest(BaseModel):
    confirm: bool = True


class StudySessionFinishedResponse(BaseModel):
    session_id: int
    status: str
