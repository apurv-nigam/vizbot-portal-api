from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.invitations.schemas import PendingInvitation


class AuthSyncResponse(BaseModel):
    user_id: UUID
    name: str | None = None
    org_id: UUID | None
    org_name: str | None
    role: str | None
    is_new: bool
    pending_invitations: list[PendingInvitation]


class UserUpdate(BaseModel):
    name: str | None = None


class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str | None
    avatar_url: str | None
    org_id: UUID | None = None
    org_name: str | None = None
    role: str | None = None
    created_at: datetime
    updated_at: datetime


class OrgUpdate(BaseModel):
    name: str | None = None
    group_categories: list[str] | None = None


class OrgResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    plan: str
    group_categories: list[str] = []
    created_at: datetime
    updated_at: datetime


class OrgCreateRequest(BaseModel):
    name: str | None = None


class OrgCreateResponse(BaseModel):
    org_id: UUID
    name: str
    slug: str
    role: str


class MemberGroupInfo(BaseModel):
    group_id: UUID
    group_name: str
    role: str


class OrgMemberResponse(BaseModel):
    user_id: UUID
    email: str
    name: str | None
    avatar_url: str | None
    role: str
    joined_at: datetime
    groups: list[MemberGroupInfo] = []


class OrgRoleUpdate(BaseModel):
    role: str  # owner, admin, member


class OrgInvitationResponse(BaseModel):
    id: UUID
    email: str
    role: str
    status: str
    invited_by_name: str | None
    created_at: datetime
    expires_at: datetime
