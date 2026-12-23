from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ForumPostRequest(BaseModel):
    title: str = Field(min_length=4, max_length=128)
    content: str = Field(min_length=4, max_length=5000)
    channel: Literal["qa", "checkin", "share", "mentor"] = "qa"
    course: str = Field(default="", max_length=64)


class ForumChannelResponse(BaseModel):
    name: str
    value: str
    desc: str


class ForumPostResponse(BaseModel):
    id: int
    author_id: Optional[int] = None
    channel: str
    course: str
    title: str
    content: str
    reply_count: int
    created_at: datetime


class ForumHomeResponse(BaseModel):
    channels: List[ForumChannelResponse]
    posts: List[ForumPostResponse]


class ForumPostCreatedResponse(BaseModel):
    post_id: int
