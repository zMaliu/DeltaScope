from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DashboardStats(BaseModel):
    submitted: int
    graded: int
    forum_posts: int
    resource_views: int


class DashboardDimension(BaseModel):
    label: str
    value: str
    percent: int


class DashboardResponse(BaseModel):
    dimensions: List[DashboardDimension]
    suggestions: List[str]
    stats: DashboardStats


class RankingRow(BaseModel):
    user_id: int
    nickname: str
    avatar_url: Optional[str] = ""
    week_score: Decimal
    total_score: Decimal
    question_id: Optional[int] = None
    teacher_comment: Optional[str] = None


class MistakeResponse(BaseModel):
    id: int
    user_id: int
    knowledge_point_id: Optional[int] = None
    knowledge_point: str = ""
    source_scene: str = ""
    source_type: str = ""
    source_id: Optional[int] = None
    title: str
    error_tag: str
    error_detail: str = ""
    confidence: Literal["low", "medium", "high"] = "medium"
    confirmation_status: str = "pending"
    verification_status: str = "AI_GENERATED"
    occurrence_count: int = 1
    student_step: Optional[str] = None
    question_snapshot: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    last_seen_at: datetime


class MistakeCorrectionRequest(BaseModel):
    status: Literal["confirmed", "corrected", "pending"]
    error_tag: Optional[str] = Field(default=None, max_length=128)
    error_detail: Optional[str] = Field(default=None, max_length=2000)
