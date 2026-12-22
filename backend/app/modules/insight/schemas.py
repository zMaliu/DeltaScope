from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel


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
