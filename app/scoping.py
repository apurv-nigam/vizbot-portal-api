"""
Data visibility scoping based on org role and group membership.

Tiers:
- Tier 1: org owner/admin → sees everything, no filtering
- Tier 2: group admin (org member, group_members.role=admin) → sees all sites/jobs in their groups
- Tier 3: group surveyor (org member, group_members.role=surveyor) → sees sites in their groups, but only their own jobs

Project group rule: being a non-admin member of a project group (is_project=True)
does NOT auto-expand to its children. Only project admins see all descendants.
"""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.groups.models import Group, GroupMember


async def get_user_group_ids(db: AsyncSession, user_id: UUID, org_id: UUID) -> list[UUID]:
    """Get group IDs the user is a direct member of."""
    result = await db.execute(
        select(GroupMember.group_id)
        .join(Group, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == user_id, Group.org_id == org_id)
    )
    return [row[0] for row in result.all()]


async def get_user_group_roles(db: AsyncSession, user_id: UUID, org_id: UUID) -> dict[UUID, str]:
    """Get {group_id: role} for all groups the user is a direct member of."""
    result = await db.execute(
        select(GroupMember.group_id, GroupMember.role)
        .join(Group, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == user_id, Group.org_id == org_id)
    )
    return {row[0]: row[1] for row in result.all()}


async def get_all_groups_info(db: AsyncSession, org_id: UUID) -> dict[UUID, tuple[UUID | None, bool]]:
    """Get all groups in the org as {id: (parent_id, is_project)} — single query for tree traversal + project check."""
    result = await db.execute(
        select(Group.id, Group.parent_id, Group.is_project).where(Group.org_id == org_id)
    )
    return {row[0]: (row[1], row[2]) for row in result.all()}


def expand_descendants(group_ids: list[UUID], all_groups: dict[UUID, tuple[UUID | None, bool]]) -> list[UUID]:
    """Expand a list of group IDs to include all descendant groups."""
    # Build parent_id lookup from the tuple dict
    expanded = set(group_ids)
    changed = True
    while changed:
        changed = False
        for gid, (parent_id, _) in all_groups.items():
            if parent_id in expanded and gid not in expanded:
                expanded.add(gid)
                changed = True
    return list(expanded)


def expand_ancestors(group_ids: list[UUID], all_groups: dict[UUID, tuple[UUID | None, bool]]) -> list[UUID]:
    """Expand a list of group IDs to include all ancestor groups."""
    expanded = set(group_ids)
    changed = True
    while changed:
        changed = False
        for gid in list(expanded):
            parent_id, _ = all_groups.get(gid, (None, False))
            if parent_id and parent_id not in expanded:
                expanded.add(parent_id)
                changed = True
    return list(expanded)


async def get_visible_group_ids(
    db: AsyncSession, user_id: UUID, org_id: UUID, role: str
) -> list[UUID] | None:
    """
    Returns the list of group IDs visible to this user, or None if they see everything.
    - owner/admin: returns None (no filtering)
    - member: returns their groups + descendants, with project exception

    Project group rule: non-admin member of a project group (is_project=True)
    sees only the project itself, not its children. Project admins see everything.
    Regular groups always expand to descendants.
    """
    if role in ("owner", "admin"):
        return None

    user_roles = await get_user_group_roles(db, user_id, org_id)
    if not user_roles:
        return []

    all_groups = await get_all_groups_info(db, org_id)

    # Split: project groups where user is NOT admin vs everything else
    expandable = []
    non_expandable = []
    for gid, grole in user_roles.items():
        _, is_project = all_groups.get(gid, (None, False))
        if is_project and grole != "admin":
            non_expandable.append(gid)
        else:
            expandable.append(gid)

    visible = set(non_expandable)
    if expandable:
        visible.update(expand_descendants(expandable, all_groups))

    return list(visible)


async def get_admin_group_ids(
    db: AsyncSession, user_id: UUID, org_id: UUID
) -> list[UUID]:
    """
    Returns group IDs where the user has admin role, expanded to include descendants.
    Admin always expands — no project exception.
    """
    roles = await get_user_group_roles(db, user_id, org_id)
    admin_groups = [gid for gid, role in roles.items() if role == "admin"]
    if not admin_groups:
        return []
    all_groups = await get_all_groups_info(db, org_id)
    return expand_descendants(admin_groups, all_groups)
