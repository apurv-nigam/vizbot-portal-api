from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_current_user, get_user_context
from app.db import get_db
from app.email.service import send_invitation_email
from app.invitations.schemas import (
    AcceptInvitationResponse,
    InvitationDetailsResponse,
    InvitationResponse,
    InviteRequest,
)
from app.invitations.service import accept_invitation, create_invitation
from app.users.models import OrgMember, Organization, User

invite_router = APIRouter(prefix="/org", tags=["org"])
invitations_router = APIRouter(prefix="/invitations", tags=["invitations"])


@invite_router.post("/invite", response_model=InvitationResponse)
async def invite_member(
    body: InviteRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only owners and admins can invite members.",
        )

    # Check if already a member
    result = await db.execute(
        select(OrgMember)
        .join(User, OrgMember.user_id == User.id)
        .where(OrgMember.org_id == ctx.org_id, User.email == body.email)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This email is already a member of your organization.",
        )

    # Check for existing invitation for this org + email
    from datetime import datetime, timedelta

    from app.invitations.models import Invitation

    result = await db.execute(
        select(Invitation).where(
            Invitation.org_id == ctx.org_id,
            Invitation.email == body.email,
        )
    )
    existing_inv = result.scalar_one_or_none()

    if existing_inv is not None:
        if existing_inv.status == "pending" and existing_inv.expires_at > datetime.utcnow():
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "A pending invitation already exists for this email.",
            )
        if existing_inv.status == "accepted":
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This invitation was already accepted.",
            )
        # Expired or declined — reset it
        existing_inv.status = "pending"
        existing_inv.role = body.role.value
        existing_inv.invited_by = ctx.user_id
        existing_inv.created_at = datetime.utcnow()
        existing_inv.expires_at = datetime.utcnow() + timedelta(days=7)
        await db.flush()
        invitation = existing_inv
    else:
        invitation = await create_invitation(
            db, ctx.org_id, body.email, body.role.value, ctx.user_id
        )

    # Get org name and inviter name for email
    result = await db.execute(
        select(Organization).where(Organization.id == ctx.org_id)
    )
    org = result.scalar_one()

    result = await db.execute(select(User).where(User.id == ctx.user_id))
    inviter = result.scalar_one()

    await db.commit()

    # Send invitation email (fire and forget, don't fail the request)
    try:
        send_invitation_email(
            to_email=body.email,
            org_name=org.name,
            role=body.role,
            invited_by=inviter.name or inviter.email,
            invitation_id=str(invitation.id),
        )
    except Exception:
        pass  # Log in production, don't fail the invite

    return InvitationResponse(
        invitation_id=invitation.id,
        email=body.email,
        role=body.role,
        status="pending",
    )


@invitations_router.get("/{invitation_id}/details", response_model=InvitationDetailsResponse)
async def get_invitation_details(
    invitation_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    from datetime import datetime

    from app.invitations.models import Invitation

    result = await db.execute(
        select(Invitation).where(Invitation.id == invitation_id)
    )
    invitation = result.scalar_one_or_none()
    if invitation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invitation not found.")

    if invitation.status == "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, "This invitation has already been accepted.")

    if invitation.status != "pending" or invitation.expires_at < datetime.utcnow():
        raise HTTPException(status.HTTP_410_GONE, "This invitation has expired.")

    result = await db.execute(
        select(Organization).where(Organization.id == invitation.org_id)
    )
    org = result.scalar_one()

    result = await db.execute(
        select(User).where(User.id == invitation.invited_by)
    )
    inviter = result.scalar_one()

    return InvitationDetailsResponse(
        email=invitation.email,
        org_name=org.name,
        role=invitation.role,
        invited_by_name=inviter.name,
    )


@invitations_router.post("/{invitation_id}/accept", response_model=AcceptInvitationResponse)
async def accept_invite(
    invitation_id: UUID,
    payload: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    NS = "https://api.annotate-vizbot.com"
    auth0_id = payload["sub"]
    email = payload.get(f"{NS}/email", "")

    # Get user
    result = await db.execute(select(User).where(User.auth0_id == auth0_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "User not synced. Call POST /auth/sync first.",
        )

    try:
        data = await accept_invitation(db, invitation_id, user.id, user.email)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))

    return AcceptInvitationResponse(**data)
