from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class AiTaskCreateRequest(BaseModel):
    """创建 SuperMath AI 任务（接口草案；详细字段以 docs/api-contract.md 为准）。"""

    scene: Literal[
        "home_guidance", "weekly_practice", "knowledge_commons", "interactive_study", "learning_archive"
    ] = "home_guidance"
    task_type: Literal["explain", "hint", "retrieve", "organize", "verify"] = "explain"
    knowledge_point_id: Optional[int] = Field(default=None, gt=0)
    question_id: Optional[int] = Field(default=None, gt=0)
    source_id: Optional[int] = Field(default=None, gt=0)
    content: str = Field(default="", max_length=5000)
    image_urls: List[str] = Field(default_factory=list, max_length=9)


class AiTaskCreatedResponse(BaseModel):
    task_id: int
    status: str = "pending"


class AiTaskResponse(BaseModel):
    task_id: int
    status: str
    task_type: str
    result: Optional[Dict[str, Any]] = None
    verification_status: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)
