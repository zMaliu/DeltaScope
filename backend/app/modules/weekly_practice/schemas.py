from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, root_validator, validator


class QuestionCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=5000)
    image_urls: List[str] = Field(min_items=1, max_items=9)
    max_score: Decimal = Field(gt=0)
    deadline: datetime

    @validator("image_urls")
    def validate_image_urls(cls, value: List[str]) -> List[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("image_urls 不能为空")
        return cleaned


class AnswerSubmitRequest(BaseModel):
    question_id: int = Field(gt=0)
    image_urls: List[str] = Field(default_factory=list, max_items=9)
    answer_text: str = Field(default="", max_length=10000)

    @validator("image_urls")
    def validate_answer_urls(cls, value: List[str]) -> List[str]:
        return [item.strip() for item in value if item and item.strip()]

    @validator("answer_text")
    def strip_answer_text(cls, value: str) -> str:
        return (value or "").strip()

    @root_validator
    def require_answer_carrier(cls, values):
        if not (values.get("image_urls") or values.get("answer_text")):
            raise ValueError("请填写作答步骤或上传作答图片")
        return values


class GradeSubmitRequest(BaseModel):
    submission_id: int = Field(gt=0)
    score: Decimal = Field(ge=0)
    teacher_comment: str = Field(default="", max_length=500)


class QuestionResponse(BaseModel):
    id: int
    teacher_id: int
    title: str
    content: str
    image_urls: List[str]
    max_score: Decimal
    deadline: datetime
    status: str


class SubmissionResponse(BaseModel):
    id: int
    question_id: int
    student_id: int
    answer_image_urls: List[str]
    answer_text: str = ""
    submit_time: datetime
    score: Optional[Decimal] = None
    teacher_comment: Optional[str] = None
    status: str


class QuestionCreatedResponse(BaseModel):
    question_id: int


class SubmissionCreatedResponse(BaseModel):
    submission_id: int


class GradeResultResponse(BaseModel):
    submission_id: int
    score: str


class WeeklyHintRequest(BaseModel):
    question_id: int = Field(gt=0)
    current_step: str = Field(default="", max_length=8000)


class WeeklyHintResponse(BaseModel):
    question_id: int
    title: str
    hint: str
    next_question: str
    verification_status: str = "AI_GENERATED"
    provider_source: str
    model: str
    task_id: int
    evidence: List[Dict[str, Any]] = Field(default_factory=list)


class WeeklyReviewResponse(BaseModel):
    submission_id: int
    question_id: int
    question_title: str
    submission: SubmissionResponse
    review: Optional[Dict[str, Any]] = None
    task: Optional[Dict[str, Any]] = None
    mistakes: List[Dict[str, Any]] = Field(default_factory=list)
