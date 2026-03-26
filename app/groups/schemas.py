from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


# --- Group schemas ---

class GroupCreate(BaseModel):
    name: str
    parent_id: UUID | None = None
    category: str | None = None
    manager_id: UUID | None = None


class GroupUpdate(BaseModel):
    name: str | None = None
    parent_id: UUID | None = None
    category: str | None = None
    manager_id: UUID | None = None


class GroupMemberResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str | None = None
    email: str | None = None
    role: str
    added_at: datetime


class GroupResponse(BaseModel):
    id: UUID
    org_id: UUID
    parent_id: UUID | None = None
    name: str
    category: str | None = None
    manager_id: UUID | None = None
    manager_name: str | None = None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    member_count: int = 0
    site_count: int = 0
    my_role: str | None = None

    model_config = {"from_attributes": True}


class GroupDetailResponse(GroupResponse):
    members: list[GroupMemberResponse] = []


# --- Group member schemas ---

class GroupMemberAdd(BaseModel):
    user_id: UUID
    role: str = "surveyor"  # admin, surveyor


class GroupMemberUpdate(BaseModel):
    role: str  # admin, surveyor
