from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class WorkflowCreate(BaseModel):
    name: str
    description: str | None = None
    asset_type: str = "image"
    project_id: UUID | None = None


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    asset_type: str | None = None
    capture_config: dict[str, Any] | None = None
    project_id: UUID | None = None


class WorkflowResponse(BaseModel):
    id: UUID
    org_id: UUID
    project_id: UUID | None = None
    name: str
    description: str | None
    asset_type: str
    capture_config: dict[str, Any] | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    job_count: int = 0
    task_count: int = 0

    model_config = {"from_attributes": True}
