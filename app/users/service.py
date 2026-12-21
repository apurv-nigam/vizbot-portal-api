import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.invitations.service import get_pending_invitations
from app.users.models import OrgMember, Organization, User


def _slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


async def sync_user(
    db: AsyncSession,
    auth0_id: str,
    email: str,
    name: str | None = None,
    avatar_url: str | None = None,
) -> dict:
    result = await db.execute(select(User).where(User.auth0_id == auth0_id))
    user = result.scalar_one_or_none()

    is_new = user is None

    if is_new and email:
        # Check if a user with this email already exists (e.g. different Auth0 account)
        result = await db.execute(select(User).where(User.email == email))
        existing = result.scalar_one_or_none()
        if existing:
            # Link existing user to new auth0_id
            existing.auth0_id = auth0_id
            if name and not existing.name:
                existing.name = name
            if avatar_url and existing.avatar_url != avatar_url:
                existing.avatar_url = avatar_url
            await db.flush()
            user = existing
            is_new = False

    if is_new:
        user = User(auth0_id=auth0_id, email=email, name=name, avatar_url=avatar_url)
        db.add(user)
        await db.flush()
    elif user is not None:
        if email and user.email != email:
            user.email = email
        if name and not user.name:
            user.name = name
        if avatar_url and user.avatar_url != avatar_url:
            user.avatar_url = avatar_url
        await db.flush()

    # Fetch membership (may not exist)
    result = await db.execute(
        select(OrgMember).where(OrgMember.user_id == user.id).limit(1)
    )
    membership = result.scalar_one_or_none()

    org_id = None
    org_name = None
    role = None

    if membership:
        result = await db.execute(
            select(Organization).where(Organization.id == membership.org_id)
        )
        org = result.scalar_one()
        org_id = org.id
        org_name = org.name
        role = membership.role

    # Get pending invitations
    pending = await get_pending_invitations(db, user.email)

    await db.commit()

    return {
        "user_id": user.id,
        "name": user.name,
        "org_id": org_id,
        "org_name": org_name,
        "role": role,
        "is_new": is_new,
        "pending_invitations": pending,
    }


async def create_org(
    db: AsyncSession,
    user_id: UUID,
    name: str | None = None,
) -> dict:
    # Check if user already has an org
    result = await db.execute(
        select(OrgMember).where(OrgMember.user_id == user_id).limit(1)
    )
    if result.scalar_one_or_none() is not None:
        raise ValueError("User already belongs to an organization")

    # Get user for default name
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one()

    if not name:
        name = f"{user.name or user.email.split('@')[0]}'s Workspace"

    slug = _slugify(name)

    org = Organization(name=name, slug=slug)
    db.add(org)
    await db.flush()

    member = OrgMember(org_id=org.id, user_id=user_id, role="owner")
    db.add(member)
    await db.flush()

    await db.commit()

    return {
        "org_id": org.id,
        "name": org.name,
        "slug": org.slug,
        "role": "owner",
    }


async def update_user(db: AsyncSession, user_id: UUID, data: dict) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one()

    for key, value in data.items():
        if value is not None:
            setattr(user, key, value)

    await db.commit()
    await db.refresh(user)
    return user


async def update_org(db: AsyncSession, org_id: UUID, data: dict) -> Organization:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one()

    if data.get("name") is not None:
        org.name = data["name"]
        org.slug = _slugify(data["name"])
    if "group_categories" in data:
        org.group_categories = data["group_categories"]

    await db.commit()
    await db.refresh(org)
    return org
