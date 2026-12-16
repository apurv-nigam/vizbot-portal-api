from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.workflows.models import Site
from app.groups.models import Group, GroupMember
from app.groups.schemas import GroupCreate, GroupMemberAdd, GroupMemberUpdate, GroupUpdate
from app.users.models import OrgMember, User
from app.scoping import get_visible_group_ids


# --- Group service ---

async def list_groups(db: AsyncSession, org_id: UUID, user_id: UUID, role: str, is_project: bool | None = None) -> list[dict]:
    member_subq = (
        select(GroupMember.group_id, func.count(GroupMember.id).label("member_count"))
        .group_by(GroupMember.group_id)
        .subquery()
    )
    site_subq = (
        select(Site.group_id, func.count(Site.id).label("site_count"))
        .group_by(Site.group_id)
        .subquery()
    )

    # Subquery to get calling user's role in each group
    my_role_subq = (
        select(GroupMember.group_id, GroupMember.role.label("my_role"))
        .where(GroupMember.user_id == user_id)
        .subquery()
    )

    # Alias for manager user lookup
    from sqlalchemy.orm import aliased
    ManagerUser = aliased(User)

    query = (
        select(Group, member_subq.c.member_count, site_subq.c.site_count, my_role_subq.c.my_role, ManagerUser.name.label("manager_name"))
        .outerjoin(member_subq, Group.id == member_subq.c.group_id)
        .outerjoin(site_subq, Group.id == site_subq.c.group_id)
        .outerjoin(my_role_subq, Group.id == my_role_subq.c.group_id)
        .outerjoin(ManagerUser, Group.manager_id == ManagerUser.id)
        .where(Group.org_id == org_id)
    )

    # Scope: members see their groups + descendants
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if not visible:
            return []
        query = query.where(Group.id.in_(visible))

    if is_project is not None:
        query = query.where(Group.is_project == is_project)

    result = await db.execute(query.order_by(Group.name))
    return [
        {
            "id": g.id,
            "org_id": g.org_id,
            "parent_id": g.parent_id,
            "name": g.name,
            "category": g.category,
            "is_project": g.is_project,
            "opcos": g.opcos or [],
            "manager_id": g.manager_id,
            "manager_name": mn,
            "created_by": g.created_by,
            "created_at": g.created_at,
            "updated_at": g.updated_at,
            "member_count": mc or 0,
            "site_count": sc or 0,
            "my_role": mr,
        }
        for g, mc, sc, mr, mn in result.all()
    ]


async def get_group(db: AsyncSession, group_id: UUID, org_id: UUID, user_id: UUID, role: str) -> dict:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    # Scope check
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None and group_id not in visible:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this group.")

    result = await db.execute(
        select(GroupMember, User)
        .join(User, GroupMember.user_id == User.id)
        .where(GroupMember.group_id == group_id)
        .order_by(GroupMember.role, User.name)
    )
    members = [
        {
            "id": gm.id,
            "user_id": gm.user_id,
            "name": user.name,
            "email": user.email,
            "role": gm.role,
            "added_at": gm.added_at,
        }
        for gm, user in result.all()
    ]

    result = await db.execute(
        select(func.count(Site.id)).where(Site.group_id == group_id)
    )
    site_count = result.scalar() or 0

    # Resolve manager name
    manager_name = None
    if group.manager_id:
        result = await db.execute(select(User.name).where(User.id == group.manager_id))
        manager_name = result.scalar_one_or_none()

    return {
        "id": group.id,
        "org_id": group.org_id,
        "parent_id": group.parent_id,
        "name": group.name,
        "category": group.category,
        "is_project": group.is_project,
        "opcos": group.opcos or [],
        "manager_id": group.manager_id,
        "manager_name": manager_name,
        "created_by": group.created_by,
        "created_at": group.created_at,
        "updated_at": group.updated_at,
        "member_count": len(members),
        "site_count": site_count,
        "members": members,
    }


async def _validate_category(db: AsyncSession, org_id: UUID, category: str | None) -> None:
    if category is None:
        return
    from app.users.models import Organization
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one()
    valid = org.group_categories or []
    if not valid:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No group categories configured. Set them in org settings first.")
    if category not in valid:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Invalid category '{category}'. Valid categories: {', '.join(valid)}")


async def _ensure_group_admin(db: AsyncSession, group_id: UUID, user_id: UUID) -> None:
    """Ensure the user is a group admin. Add them if not a member, upgrade if surveyor."""
    result = await db.execute(
        select(GroupMember).where(GroupMember.group_id == group_id, GroupMember.user_id == user_id)
    )
    member = result.scalar_one_or_none()
    if member is None:
        db.add(GroupMember(group_id=group_id, user_id=user_id, role="admin"))
    elif member.role != "admin":
        member.role = "admin"


async def create_group(
    db: AsyncSession, org_id: UUID, user_id: UUID, data: GroupCreate
) -> dict:
    await _validate_category(db, org_id, data.category)
    group = Group(org_id=org_id, name=data.name, parent_id=data.parent_id, category=data.category, is_project=data.is_project, manager_id=data.manager_id, created_by=user_id)
    db.add(group)
    await db.commit()
    await db.refresh(group)

    # Creator is always admin
    await _ensure_group_admin(db, group.id, user_id)
    # Manager is also admin (if different from creator)
    if data.manager_id and data.manager_id != user_id:
        await _ensure_group_admin(db, group.id, data.manager_id)
    await db.commit()

    return {
        **{c.key: getattr(group, c.key) for c in Group.__table__.columns},
        "member_count": 1 + (1 if data.manager_id and data.manager_id != user_id else 0),
        "site_count": 0,
    }


async def update_group(
    db: AsyncSession, group_id: UUID, org_id: UUID, data: GroupUpdate, user_id: UUID, role: str
) -> dict:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    if data.category is not None:
        await _validate_category(db, org_id, data.category)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(group, key, value)
    # If manager changed, ensure they're a group admin
    if data.manager_id is not None:
        await _ensure_group_admin(db, group_id, data.manager_id)
    await db.commit()
    await db.refresh(group)
    return await get_group(db, group_id, org_id, user_id, role)


async def delete_group(db: AsyncSession, group_id: UUID, org_id: UUID) -> None:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    # Check all dependencies
    reasons = []

    result = await db.execute(
        select(func.count(Group.id)).where(Group.parent_id == group_id)
    )
    child_count = result.scalar() or 0
    if child_count:
        reasons.append({"type": "child_groups", "count": child_count})

    result = await db.execute(
        select(func.count(Site.id)).where(Site.group_id == group_id)
    )
    site_count = result.scalar() or 0
    if site_count:
        reasons.append({"type": "sites", "count": site_count})

    result = await db.execute(
        select(func.count(GroupMember.id)).where(GroupMember.group_id == group_id)
    )
    member_count = result.scalar() or 0
    if member_count:
        reasons.append({"type": "members", "count": member_count})

    from app.workflows.models import Workflow
    result = await db.execute(
        select(func.count(Workflow.id)).where(Workflow.project_id == group_id)
    )
    workflow_count = result.scalar() or 0
    if workflow_count:
        reasons.append({"type": "workflows", "count": workflow_count})

    if reasons:
        parts = []
        for r in reasons:
            parts.append(f"{r['count']} {r['type'].replace('_', ' ')}")
        detail = f"Cannot delete group. It has {', '.join(parts)}. Remove them first."
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={"detail": detail, "reasons": reasons},
        )

    await db.delete(group)
    await db.commit()


# --- Group member service ---

async def _find_project_ancestor(db: AsyncSession, group_id: UUID, org_id: UUID) -> UUID | None:
    """Walk up the group tree to find the project ancestor (is_project=True). Returns None if group is itself a project or has no project ancestor."""
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    group = result.scalar_one_or_none()
    if not group:
        return None
    if group.is_project:
        return None  # this IS the project — no parent project to check

    # Walk up
    current = group
    while current.parent_id:
        result = await db.execute(select(Group).where(Group.id == current.parent_id))
        parent = result.scalar_one_or_none()
        if not parent:
            break
        if parent.is_project:
            return parent.id
        current = parent
    return None


async def add_member(
    db: AsyncSession, group_id: UUID, org_id: UUID, data: GroupMemberAdd
) -> dict:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    group = result.scalar_one_or_none()
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    result = await db.execute(
        select(OrgMember).where(OrgMember.org_id == org_id, OrgMember.user_id == data.user_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User not in this organization")

    # If this is a non-project group, check that user is in the parent project first
    if not group.is_project:
        project_id = await _find_project_ancestor(db, group_id, org_id)
        if project_id:
            result = await db.execute(
                select(GroupMember).where(GroupMember.group_id == project_id, GroupMember.user_id == data.user_id)
            )
            if result.scalar_one_or_none() is None:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "User must be a member of the project first.")

    result = await db.execute(
        select(GroupMember).where(GroupMember.group_id == group_id, GroupMember.user_id == data.user_id)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User is already a group member")

    member = GroupMember(group_id=group_id, user_id=data.user_id, role=data.role)
    db.add(member)
    await db.commit()
    await db.refresh(member)

    result = await db.execute(select(User).where(User.id == data.user_id))
    user = result.scalar_one()

    return {
        "id": member.id,
        "user_id": member.user_id,
        "name": user.name,
        "email": user.email,
        "role": member.role,
        "added_at": member.added_at,
    }


async def remove_member(
    db: AsyncSession, group_id: UUID, user_id: UUID, org_id: UUID
) -> None:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    result = await db.execute(
        select(GroupMember).where(GroupMember.group_id == group_id, GroupMember.user_id == user_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    await db.delete(member)
    await db.commit()


async def update_member_role(
    db: AsyncSession, group_id: UUID, user_id: UUID, org_id: UUID, data: GroupMemberUpdate
) -> dict:
    if data.role not in ("admin", "surveyor"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Role must be admin or surveyor.")

    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    result = await db.execute(
        select(GroupMember).where(GroupMember.group_id == group_id, GroupMember.user_id == user_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")

    member.role = data.role
    await db.commit()
    await db.refresh(member)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one()

    return {
        "id": member.id,
        "user_id": member.user_id,
        "name": user.name,
        "email": user.email,
        "role": member.role,
        "added_at": member.added_at,
    }
