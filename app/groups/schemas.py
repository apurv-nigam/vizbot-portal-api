from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator


# --- Group schemas ---

class GroupCreate(BaseModel):
    name: str
    parent_id: UUID | None = None
    category: str | None = None
    is_project: bool = False
    manager_id: UUID | None = None


class GroupUpdate(BaseModel):
    name: str | None = None
    parent_id: UUID | None = None
    category: str | None = None
    is_project: bool | None = None
    manager_id: UUID | None = None
    opcos: list[str] | None = None

    @field_validator("opcos")
    @classmethod
    def _clean_opcos(cls, value):
        if value is None:
            return value
        cleaned, seen = [], set()
        for name in value:
            name = " ".join(name.split())
            if not name or name.lower() in seen:
                continue
            if len(name) > 60:
                raise ValueError("Operator names can be at most 60 characters.")
            seen.add(name.lower())
            cleaned.append(name)
        if len(cleaned) > 50:
            raise ValueError("A project can have at most 50 operators.")
        return cleaned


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
    is_project: bool = False
    opcos: list[str] = []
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
