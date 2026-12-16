from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_user_context
from app.db import get_db
from app.groups import service
from app.groups.schemas import (
    GroupCreate,
    GroupDetailResponse,
    GroupMemberAdd,
    GroupMemberResponse,
    GroupMemberUpdate,
    GroupResponse,
    GroupUpdate,
)

router = APIRouter(prefix="/groups", tags=["groups"])


def _require_org(ctx: UserContext) -> UUID:
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    return ctx.org_id


def _require_group_admin_or_owner(ctx: UserContext, group_role: str | None) -> None:
    """Requires org owner/admin OR group admin role."""
    if ctx.role in ("owner", "admin"):
        return
    if group_role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Group admin access required.")


async def _get_group_role(db: AsyncSession, group_id: UUID, user_id: UUID) -> str | None:
    from app.groups.models import GroupMember
    from sqlalchemy import select
    result = await db.execute(
        select(GroupMember.role).where(
            GroupMember.group_id == group_id, GroupMember.user_id == user_id
        )
    )
    return result.scalar_one_or_none()


# --- Group endpoints ---

@router.get("", response_model=list[GroupResponse])
async def list_groups(
    is_project: bool | None = None,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.list_groups(db, org_id, ctx.user_id, ctx.role, is_project=is_project)


@router.post("", response_model=GroupResponse, status_code=201)
async def create_group(
    data: GroupCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required to create groups.")
    return await service.create_group(db, org_id, ctx.user_id, data)


@router.get("/{group_id}", response_model=GroupDetailResponse)
async def get_group(
    group_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.get_group(db, group_id, org_id, ctx.user_id, ctx.role)


@router.patch("/{group_id}", response_model=GroupDetailResponse)
async def update_group(
    group_id: UUID,
    data: GroupUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    group_role = await _get_group_role(db, group_id, ctx.user_id)
    _require_group_admin_or_owner(ctx, group_role)
    return await service.update_group(db, group_id, org_id, data, ctx.user_id, ctx.role)


@router.delete("/{group_id}", status_code=204)
async def delete_group(
    group_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only org owner can delete groups.")
    await service.delete_group(db, group_id, org_id)


# --- Group member endpoints ---

@router.post("/{group_id}/members", response_model=GroupMemberResponse, status_code=201)
async def add_member(
    group_id: UUID,
    data: GroupMemberAdd,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    group_role = await _get_group_role(db, group_id, ctx.user_id)
    _require_group_admin_or_owner(ctx, group_role)
    return await service.add_member(db, group_id, org_id, data)


@router.patch("/{group_id}/members/{user_id}", response_model=GroupMemberResponse)
async def update_member_role(
    group_id: UUID,
    user_id: UUID,
    data: GroupMemberUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    group_role = await _get_group_role(db, group_id, ctx.user_id)
    _require_group_admin_or_owner(ctx, group_role)
    return await service.update_member_role(db, group_id, user_id, org_id, data)


@router.delete("/{group_id}/members/{user_id}", status_code=204)
async def remove_member(
    group_id: UUID,
    user_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    group_role = await _get_group_role(db, group_id, ctx.user_id)
    _require_group_admin_or_owner(ctx, group_role)
    await service.remove_member(db, group_id, user_id, org_id)
