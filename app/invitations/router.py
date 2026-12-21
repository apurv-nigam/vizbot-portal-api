import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_current_user, get_user_context
from app.scoping import expand_descendants, get_all_groups_info
from app.db import get_db
from app.email.service import send_invitation_email
from app.invitations.schemas import (
    AcceptInvitationResponse,
    AddUserRequest,
    AddUserResponse,
    NewUserRole,
    InvitationDetailsResponse,
    InvitationResponse,
    InviteRequest,
)
from app.invitations.service import accept_invitation, create_invitation
from app.users.models import OrgMember, Organization, User

logger = logging.getLogger(__name__)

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


@invite_router.post("/users", response_model=AddUserResponse, status_code=201)
async def add_user(
    body: AddUserRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    """Add a person directly: no invitation to accept. They sign in with an emailed code
    (or a password they set with "Forgot password"), and land straight in the organisation."""
    import asyncio

    from app.auth0_admin import register_user
    from app.groups.models import Group, GroupMember

    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only owners and admins can add users.")

    project = None
    if body.role != NewUserRole.admin:
        if not body.project_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose the project for this manager or technician.")
        project = (await db.execute(
            select(Group).where(Group.id == body.project_id, Group.org_id == ctx.org_id, Group.parent_id.is_(None))
        )).scalar_one_or_none()
        if project is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found.")

    user = (await db.execute(select(User).where(func.lower(User.email) == body.email))).scalar_one_or_none()
    if user is not None:
        member = (await db.execute(select(OrgMember).where(OrgMember.user_id == user.id))).scalar_one_or_none()
        if member is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This person already has an account in your organization."
                if member.org_id == ctx.org_id else "This email already belongs to another organization.",
            )
    else:
        # Linked to their real login the first time they sign in with this email.
        user = User(auth0_id=f"pending|{body.email}", email=body.email, name=body.name)
        db.add(user)
        await db.flush()

    db.add(OrgMember(
        org_id=ctx.org_id, user_id=user.id,
        role="admin" if body.role == NewUserRole.admin else "member",
        invited_by=ctx.user_id,
    ))
    if project is not None:
        # The project and every circle (group) inside it: only members of a site's
        # circle can be its technician or be given its jobs.
        group_role = "admin" if body.role == NewUserRole.manager else "surveyor"
        group_ids = expand_descendants([project.id], await get_all_groups_info(db, ctx.org_id))
        for group_id in group_ids:
            db.add(GroupMember(group_id=group_id, user_id=user.id, role=group_role))
    await db.flush()

    # Register the email with Auth0 before saving, so nobody is added who then can't sign in.
    try:
        await asyncio.to_thread(register_user, body.email, body.name)
    except Exception:
        logger.exception("Could not register %s with Auth0", body.email)
        await db.rollback()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not set up sign-in for this person. Try again.")
    await db.commit()

    return AddUserResponse(user_id=user.id, name=body.name, email=body.email, role=body.role, project_id=body.project_id)
