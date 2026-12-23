from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, validator


class ForumPostRequest(BaseModel):
    title: str = Field(min_length=4, max_length=128)
    content: str = Field(min_length=4, max_length=5000)
    channel: Literal["qa", "checkin", "share", "mentor"] = "qa"
    course: str = Field(default="", max_length=64)


class ForumChannelResponse(BaseModel):
    name: str
    value: str
    desc: str


class ForumReplyRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)

    @validator("content")
    def strip_reply(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("回复内容不能为空")
        return cleaned


class ForumReplyResponse(BaseModel):
    id: int
    author_id: int
    author_name: str = ""
    content: str
    created_at: datetime


class CardLinkResponse(BaseModel):
    id: int
    title: str
    status: str
    version: int
    verification_status: str
    updated_at: datetime


class ForumPostResponse(BaseModel):
    id: int
    author_id: Optional[int] = None
    author_name: str = ""
    channel: str
    course: str
    title: str
    content: str
    reply_count: int
    created_at: datetime
    replies: List[ForumReplyResponse] = Field(default_factory=list)
    knowledge_card: Optional[CardLinkResponse] = None


class ForumHomeResponse(BaseModel):
    channels: List[ForumChannelResponse]
    posts: List[ForumPostResponse]


class ForumPostCreatedResponse(BaseModel):
    post_id: int


class ForumReplyCreatedResponse(BaseModel):
    reply_id: int


class CardUpdateRequest(BaseModel):
    title: str = Field(min_length=4, max_length=128)
    summary: str = Field(default="", max_length=500)
    content: str = Field(min_length=4, max_length=20000)
    course: str = Field(default="", max_length=64)
    knowledge_point: str = Field(default="", max_length=128)
    tags: List[str] = Field(default_factory=list, max_length=12)

    @validator("title", "summary", "content", "course", "knowledge_point")
    def strip_fields(cls, value: str) -> str:
        return value.strip()


class KnowledgeCardResponse(BaseModel):
    id: int
    author_id: int
    author_name: str = ""
    source_post_id: Optional[int] = None
    title: str
    summary: str = ""
    content: str
    course: str = ""
    knowledge_point: str = ""
    tags: List[str] = Field(default_factory=list)
    related_post_ids: List[int] = Field(default_factory=list)
    related_posts: List[Dict[str, Any]] = Field(default_factory=list)
    source_refs: List[Dict[str, Any]] = Field(default_factory=list)
    status: Literal["draft", "published", "rejected"]
    version: int
    verification_status: str = "AI_GENERATED"
    ai_task_id: Optional[int] = None
    is_owner: bool = False
    created_at: datetime
    updated_at: datetime
    confirmed_at: Optional[datetime] = None
    revisions: List[Dict[str, Any]] = Field(default_factory=list)
