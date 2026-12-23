from typing import List, Optional

from pydantic import BaseModel


class ResourceFilterResponse(BaseModel):
    label: str
    value: str


class ResourceSummaryResponse(BaseModel):
    id: int
    category: str
    course: str
    title: str
    summary: str
    status: str
    sort_order: int


class ResourceCenterResponse(BaseModel):
    filters: List[ResourceFilterResponse]
    resources: List[ResourceSummaryResponse]


class ResourceDetailResponse(BaseModel):
    id: int
    category: str
    course: str
    title: str
    summary: str
    status: str


class KnowledgeNodeResponse(BaseModel):
    id: int
    parent_id: Optional[int] = None
    course: str
    name: str
    description: str
    difficulty: int
    sort_order: int
    status: str


class KnowledgeGraphResponse(BaseModel):
    nodes: List[KnowledgeNodeResponse]
    rules: List[str]
