from datetime import datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    limit: int
    has_more: bool


class JobCreate(BaseModel):
    title: str
    assigned_to: UUID
    workflow_id: UUID | None = None
    site_id: UUID | None = None
    due_date: datetime | None = None
    location: str | None = None
    instructions: str | None = None


class JobResponse(BaseModel):
    id: UUID
    workflow_id: UUID
    org_id: UUID
    site_id: UUID | None = None
    site_name: str | None = None
    title: str
    status: str
    assigned_to: UUID
    assigned_to_name: str | None = None
    assigned_to_email: str | None = None
    due_date: datetime | None
    location: str | None
    instructions: str | None
    submissions: dict[str, Any] | None
    reviewed_at: datetime | None = None
    reviewed_by: UUID | None = None
    rework_comments: dict[str, Any] | None = None
    rework_count: int = 0
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    capture_config: dict[str, Any] | None = None

    model_config = {"from_attributes": True}


class MyJobResponse(BaseModel):
    id: UUID
    workflow_id: UUID
    workflow_name: str
    org_id: UUID
    title: str
    status: str
    assigned_to: UUID
    due_date: datetime | None
    location: str | None
    instructions: str | None
    submissions: dict[str, Any] | None
    rework_comments: dict[str, Any] | None = None
    rework_count: int = 0
    created_at: datetime
    updated_at: datetime


class JobSubmitRequest(BaseModel):
    submissions: dict[str, Any]


class ReassignRequest(BaseModel):
    assigned_to: UUID


class ReworkRequest(BaseModel):
    comments: dict[str, str]


class BulkJobCreate(BaseModel):
    assigned_to: UUID
    group_id: UUID
    due_date: datetime | None = None
    instructions: str | None = None
    site_ids: list[UUID] | None = None


class JobsDelete(BaseModel):
    job_ids: list[UUID] = Field(min_length=1, max_length=500)


class JobsDeleted(BaseModel):
    deleted: int
