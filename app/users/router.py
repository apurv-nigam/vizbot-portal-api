from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_current_user, get_user_context
from app.db import get_db
from sqlalchemy import func, select

from app.users.schemas import (
    AuthSyncResponse,
    OrgCreateRequest,
    OrgCreateResponse,
    OrgInvitationResponse,
    OrgMemberResponse,
    OrgResponse,
    OrgRoleUpdate,
    OrgUpdate,
    UserResponse,
    UserUpdate,
)
from app.users.service import create_org, sync_user, update_org, update_user

auth_router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])
org_router = APIRouter(prefix="/org", tags=["org"])


NS = "https://api.annotate-vizbot.com"


@auth_router.post("/sync", response_model=AuthSyncResponse)
async def auth_sync(
    token_payload: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not token_payload.get(f"{NS}/email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="email_not_verified",
        )

    auth0_id = token_payload["sub"]
    email = token_payload.get(f"{NS}/email", "")
    name = token_payload.get(f"{NS}/name")
    avatar_url = token_payload.get(f"{NS}/picture")

    result = await sync_user(db, auth0_id, email, name=name, avatar_url=avatar_url)
    return result


@users_router.get("/me", response_model=UserResponse)
async def get_me(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    from app.users.models import OrgMember, Organization, User

    result = await db.execute(select(User).where(User.id == ctx.user_id))
    user = result.scalar_one()

    org_name = None
    if ctx.org_id:
        result = await db.execute(select(Organization).where(Organization.id == ctx.org_id))
        org = result.scalar_one_or_none()
        if org:
            org_name = org.name

    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        avatar_url=user.avatar_url,
        org_id=ctx.org_id,
        org_name=org_name,
        role=ctx.role,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@users_router.patch("/me", response_model=UserResponse)
async def patch_me(
    body: UserUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    user = await update_user(db, ctx.user_id, body.model_dump(exclude_unset=True))
    return user


@org_router.get("", response_model=OrgResponse)
async def get_org(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    from app.users.models import Organization
    result = await db.execute(select(Organization).where(Organization.id == ctx.org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization not found.")
    return OrgResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan=org.plan,
        group_categories=org.group_categories or [],
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@org_router.post("", response_model=OrgCreateResponse)
async def create_organization(
    body: OrgCreateRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await create_org(db, ctx.user_id, name=body.name)
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    return result


@org_router.patch("", response_model=OrgResponse)
async def patch_org(
    body: OrgUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.org_id is None:
        try:
            result = await create_org(db, ctx.user_id, name=body.name)
        except ValueError as e:
            raise HTTPException(status.HTTP_409_CONFLICT, str(e))
        return result

    # Validate group_categories if provided
    if body.group_categories is not None:
        if ctx.role not in ("owner", "admin"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only org owner/admin can manage group categories.")
        if len(body.group_categories) > 10:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Maximum 10 categories allowed.")
        if len(set(body.group_categories)) != len(body.group_categories):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Duplicate categories not allowed.")
        for cat in body.group_categories:
            if len(cat) > 30:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Category '{cat}' exceeds 30 characters.")

        # Check if any removed category is in use
        from app.users.models import Organization
        from app.groups.models import Group
        result = await db.execute(select(Organization).where(Organization.id == ctx.org_id))
        org = result.scalar_one()
        current_cats = set(org.group_categories or [])
        new_cats = set(body.group_categories)
        removed = current_cats - new_cats
        if removed:
            for cat in removed:
                result = await db.execute(
                    select(func.count(Group.id)).where(Group.org_id == ctx.org_id, Group.category == cat)
                )
                count = result.scalar() or 0
                if count > 0:
                    raise HTTPException(
                        status.HTTP_400_BAD_REQUEST,
                        f"Cannot remove category '{cat}' — {count} group(s) are using it. Reassign them first."
                    )

    org = await update_org(db, ctx.org_id, body.model_dump(exclude_unset=True))
    return org


@org_router.get("/members", response_model=list[OrgMemberResponse])
async def list_members(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only org owner/admin can view all members.")

    from app.users.models import OrgMember, User
    from app.groups.models import Group, GroupMember
    from app.users.schemas import MemberGroupInfo

    # Get all org members
    result = await db.execute(
        select(OrgMember, User)
        .join(User, OrgMember.user_id == User.id)
        .where(OrgMember.org_id == ctx.org_id)
        .order_by(OrgMember.joined_at)
    )
    members = result.all()

    # Get all group memberships for these users in one query
    user_ids = [m.user_id for m, _ in members]
    grp_result = await db.execute(
        select(GroupMember.user_id, GroupMember.role, Group.id, Group.name)
        .join(Group, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id.in_(user_ids), Group.org_id == ctx.org_id)
        .order_by(Group.name)
    )
    # Build {user_id: [groups]}
    user_groups: dict = {}
    for uid, grole, gid, gname in grp_result.all():
        user_groups.setdefault(uid, []).append(
            MemberGroupInfo(group_id=gid, group_name=gname, role=grole)
        )

    return [
        OrgMemberResponse(
            user_id=member.user_id,
            email=user.email,
            name=user.name,
            avatar_url=user.avatar_url,
            role=member.role,
            joined_at=member.joined_at,
            groups=user_groups.get(member.user_id, []),
        )
        for member, user in members
    ]


@org_router.get("/members/search", response_model=list[OrgMemberResponse])
async def search_members(
    q: str,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    """Search org members by name or email. Min 2 characters. Available to any org member."""
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    if len(q.strip()) < 2:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Search query must be at least 2 characters.")

    from app.users.models import OrgMember, User

    result = await db.execute(
        select(OrgMember, User)
        .join(User, OrgMember.user_id == User.id)
        .where(
            OrgMember.org_id == ctx.org_id,
            (User.name.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%"))
        )
        .order_by(User.name)
        .limit(20)
    )
    return [
        OrgMemberResponse(
            user_id=member.user_id,
            email=user.email,
            name=user.name,
            avatar_url=user.avatar_url,
            role=member.role,
            joined_at=member.joined_at,
        )
        for member, user in result.all()
    ]


@org_router.patch("/members/{user_id}/role", response_model=OrgMemberResponse)
async def update_member_role(
    user_id: str,
    body: OrgRoleUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only org owner or admin can change roles.")
    # Admins can only set member/admin, not owner
    if ctx.role == "admin" and body.role == "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only org owner can promote to owner.")
    if body.role not in ("owner", "admin", "member"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Role must be owner, admin, or member.")

    from uuid import UUID as _UUID
    from app.users.models import OrgMember, User

    target_id = _UUID(user_id)
    result = await db.execute(
        select(OrgMember).where(OrgMember.org_id == ctx.org_id, OrgMember.user_id == target_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found.")
    if member.user_id == ctx.user_id and body.role != "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot downgrade your own role.")

    # Prevent removing the last owner
    if member.role == "owner" and body.role != "owner":
        owner_count = await db.execute(
            select(func.count(OrgMember.id)).where(
                OrgMember.org_id == ctx.org_id, OrgMember.role == "owner"
            )
        )
        if (owner_count.scalar() or 0) <= 1:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Cannot demote the last owner. Promote another user to owner first.",
            )

    member.role = body.role
    await db.commit()
    await db.refresh(member)

    result = await db.execute(select(User).where(User.id == target_id))
    user = result.scalar_one()
    return OrgMemberResponse(
        user_id=member.user_id,
        email=user.email,
        name=user.name,
        avatar_url=user.avatar_url,
        role=member.role,
        joined_at=member.joined_at,
    )


@org_router.get("/invitations", response_model=list[OrgInvitationResponse])
async def list_invitations(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")

    from app.invitations.models import Invitation
    from app.users.models import User

    result = await db.execute(
        select(Invitation, User)
        .join(User, Invitation.invited_by == User.id)
        .where(
            Invitation.org_id == ctx.org_id,
            Invitation.status == "pending",
        )
        .order_by(Invitation.created_at.desc())
    )
    return [
        OrgInvitationResponse(
            id=inv.id,
            email=inv.email,
            role=inv.role,
            status=inv.status,
            invited_by_name=inviter.name,
            created_at=inv.created_at,
            expires_at=inv.expires_at,
        )
        for inv, inviter in result.all()
    ]
