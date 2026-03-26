from enum import Enum
from uuid import UUID

from pydantic import BaseModel


class InviteRole(str, Enum):
    admin = "admin"
    member = "member"


class InviteRequest(BaseModel):
    email: str
    role: InviteRole = InviteRole.member


class InvitationResponse(BaseModel):
    invitation_id: UUID
    email: str
    role: str
    status: str


class PendingInvitation(BaseModel):
    id: UUID
    org_id: UUID
    org_name: str
    role: str
    invited_by_name: str | None


class AcceptInvitationResponse(BaseModel):
    org_id: UUID
    org_name: str
    role: str


class InvitationDetailsResponse(BaseModel):
    email: str
    org_name: str
    role: str
    invited_by_name: str | None
