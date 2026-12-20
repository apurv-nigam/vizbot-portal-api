from enum import Enum
from uuid import UUID

from pydantic import BaseModel, field_validator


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


class NewUserRole(str, Enum):
    admin = "admin"            # the whole organisation
    manager = "manager"        # admin of one project: creates and assigns jobs
    technician = "technician"  # field worker on one project


class AddUserRequest(BaseModel):
    name: str
    email: str
    role: NewUserRole
    project_id: UUID | None = None  # required for manager and technician

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Enter a name")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        import re

        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Enter a valid email address")
        return v


class AddUserResponse(BaseModel):
    user_id: UUID
    name: str
    email: str
    role: NewUserRole
    project_id: UUID | None = None
