from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_user_context
from app.db import get_db
from app.sites import service
from app.sites.schemas import (
    AssetTypeCreate, AssetTypeResponse, SiteCreate, SiteInventoryUpdate, SiteResponse, SiteTransfer, SiteUpdate,
)

router = APIRouter(prefix="/sites", tags=["sites"])
group_sites_router = APIRouter(prefix="/groups", tags=["sites"])


def _require_org(ctx: UserContext) -> UUID:
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    return ctx.org_id


# --- Flat site endpoints ---

@router.get("", response_model=list[SiteResponse])
async def list_all_sites(
    state: str | None = None,
    district: str | None = None,
    site_type: str | None = None,
    search: str | None = None,
    assigned: str | None = None,
    group_id: UUID | None = None,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.list_all_sites(db, org_id, ctx.user_id, ctx.role, state, district, site_type, search, assigned, group_id)


# The asset-type routes are declared before "/{site_id}" so "asset-types" is not read as a site id.
@router.get("/asset-types", response_model=list[AssetTypeResponse])
async def list_asset_types(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.list_asset_types(db, org_id)


@router.post("/asset-types", response_model=AssetTypeResponse, status_code=201)
async def create_asset_type(
    data: AssetTypeCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    return await service.create_asset_type(db, org_id, data)


@router.delete("/asset-types/{asset_type_id}", status_code=204)
async def delete_asset_type(
    asset_type_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    await service.delete_asset_type(db, asset_type_id, org_id)


@router.get("/{site_id}", response_model=SiteResponse)
async def get_site(
    site_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.get_site(db, site_id, org_id, ctx.user_id, ctx.role)


@router.patch("/{site_id}", response_model=SiteResponse)
async def update_site(
    site_id: UUID,
    data: SiteUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    return await service.update_site(db, site_id, org_id, data)


@router.put("/{site_id}/inventory", response_model=SiteResponse)
async def replace_site_inventory(
    site_id: UUID,
    data: SiteInventoryUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    return await service.replace_site_inventory(db, site_id, org_id, ctx.user_id, ctx.role, data)


@router.delete("/{site_id}", status_code=204)
async def delete_site(
    site_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    await service.delete_site(db, site_id, org_id)


@router.post("/{site_id}/transfer", response_model=SiteResponse)
async def transfer_site(
    site_id: UUID,
    data: SiteTransfer,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required to transfer sites.")
    return await service.transfer_site(db, site_id, org_id, data)


# --- Group-scoped site endpoints ---

@group_sites_router.get("/{group_id}/sites", response_model=list[SiteResponse])
async def list_group_sites(
    group_id: UUID,
    state: str | None = None,
    district: str | None = None,
    site_type: str | None = None,
    search: str | None = None,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.list_sites_in_group(db, group_id, org_id, ctx.user_id, ctx.role, state, district, site_type, search)


@group_sites_router.post("/{group_id}/sites", response_model=SiteResponse, status_code=201)
async def create_site_in_group(
    group_id: UUID,
    data: SiteCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    return await service.create_site(db, group_id, org_id, data)


@group_sites_router.post("/{group_id}/sites/bulk", response_model=list[SiteResponse], status_code=201)
async def bulk_create_sites_in_group(
    group_id: UUID,
    data: list[SiteCreate],
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")
    return await service.bulk_create_sites(db, group_id, org_id, data)
