from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.invitations.models import Invitation
from app.users.models import OrgMember, Organization, User


async def get_pending_invitations(db: AsyncSession, email: str) -> list[dict]:
    result = await db.execute(
        select(Invitation, Organization, User)
        .join(Organization, Invitation.org_id == Organization.id)
        .join(User, Invitation.invited_by == User.id)
        .where(
            Invitation.email == email,
            Invitation.status == "pending",
            Invitation.expires_at > datetime.utcnow(),
        )
    )
    rows = result.all()
    return [
        {
            "id": inv.id,
            "org_id": inv.org_id,
            "org_name": org.name,
            "role": inv.role,
            "invited_by_name": inviter.name,
        }
        for inv, org, inviter in rows
    ]


async def create_invitation(
    db: AsyncSession,
    org_id: UUID,
    email: str,
    role: str,
    invited_by: UUID,
) -> Invitation:
    invitation = Invitation(
        org_id=org_id,
        email=email,
        role=role,
        invited_by=invited_by,
    )
    db.add(invitation)
    await db.flush()
    return invitation


async def accept_invitation(
    db: AsyncSession,
    invitation_id: UUID,
    user_id: UUID,
    user_email: str,
) -> dict:
    result = await db.execute(
        select(Invitation).where(Invitation.id == invitation_id)
    )
    invitation = result.scalar_one_or_none()

    if invitation is None:
        raise ValueError("Invitation not found")
    if invitation.email != user_email:
        raise ValueError("Invitation email does not match your account")
    if invitation.status != "pending":
        raise ValueError("Invitation is no longer pending")
    if invitation.expires_at < datetime.utcnow():
        raise ValueError("Invitation has expired")

    member = OrgMember(
        org_id=invitation.org_id,
        user_id=user_id,
        role=invitation.role,
        invited_by=invitation.invited_by,
    )
    db.add(member)

    invitation.status = "accepted"
    await db.flush()

    result = await db.execute(
        select(Organization).where(Organization.id == invitation.org_id)
    )
    org = result.scalar_one()

    await db.commit()

    return {
        "org_id": org.id,
        "org_name": org.name,
        "role": invitation.role,
    }
