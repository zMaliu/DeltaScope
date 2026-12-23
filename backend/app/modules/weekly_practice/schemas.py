from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field, validator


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
    image_urls: List[str] = Field(min_items=1, max_items=9)

    @validator("image_urls")
    def validate_answer_urls(cls, value: List[str]) -> List[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("image_urls 不能为空")
        return cleaned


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
