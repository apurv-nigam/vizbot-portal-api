from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import or_

from app.workflows.models import AssetType, Site, SiteAsset
from app.groups.models import Group, GroupMember
from app.users.models import User
from app.sites.schemas import SiteCreate, SiteUpdate, SiteTransfer
from app.scoping import get_visible_group_ids


def _site_dict(s: Site, technician_name: str | None = None) -> dict:
    data = {c.key: getattr(s, c.key) for c in Site.__table__.columns}
    data["metadata"] = s.metadata_
    data["technician_name"] = technician_name
    return data


async def list_all_sites(
    db: AsyncSession, org_id: UUID,
    user_id: UUID, role: str,
    state: str | None = None, district: str | None = None,
    site_type: str | None = None, search: str | None = None,
    assigned: str | None = None, group_id: UUID | None = None,
) -> list[dict]:
    from sqlalchemy.orm import aliased
    TechUser = aliased(User)

    query = (
        select(Site, TechUser.name.label("tech_name"))
        .outerjoin(TechUser, Site.technician_id == TechUser.id)
        .where(Site.org_id == org_id)
    )

    # Scope by group membership
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if not visible:
            return []
        query = query.where(Site.group_id.in_(visible))

    if state:
        query = query.where(Site.state == state)
    if district:
        query = query.where(Site.district == district)
    if site_type:
        query = query.where(Site.site_type == site_type)
    if search:
        query = query.where(Site.name.ilike(f"%{search}%") | Site.code.ilike(f"%{search}%"))
    if assigned == "unassigned":
        query = query.where(Site.group_id.is_(None))
    elif assigned == "assigned":
        query = query.where(Site.group_id.isnot(None))
    if group_id:
        query = query.where(Site.group_id == group_id)
    result = await db.execute(query.order_by(Site.name))
    return [_site_dict(s, tn) for s, tn in result.all()]


async def list_sites_in_group(
    db: AsyncSession, group_id: UUID, org_id: UUID,
    user_id: UUID, role: str,
    state: str | None = None, district: str | None = None,
    site_type: str | None = None, search: str | None = None,
) -> list[dict]:
    # Scope check
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None and group_id not in visible:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this group's sites.")
    from sqlalchemy.orm import aliased
    TechUser = aliased(User)
    query = (
        select(Site, TechUser.name.label("tech_name"))
        .outerjoin(TechUser, Site.technician_id == TechUser.id)
        .where(Site.group_id == group_id, Site.org_id == org_id)
    )
    if state:
        query = query.where(Site.state == state)
    if district:
        query = query.where(Site.district == district)
    if site_type:
        query = query.where(Site.site_type == site_type)
    if search:
        query = query.where(Site.name.ilike(f"%{search}%") | Site.code.ilike(f"%{search}%"))
    result = await db.execute(query.order_by(Site.name))
    return [_site_dict(s, tn) for s, tn in result.all()]


async def get_site(db: AsyncSession, site_id: UUID, org_id: UUID, user_id: UUID, role: str) -> dict:
    from sqlalchemy.orm import aliased
    TechUser = aliased(User)
    result = await db.execute(
        select(Site, TechUser.name.label("tech_name"))
        .outerjoin(TechUser, Site.technician_id == TechUser.id)
        .where(Site.id == site_id, Site.org_id == org_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found")
    site, tech_name = row

    # Scope check for members
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if not site.group_id or site.group_id not in visible:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this site.")

    data = _site_dict(site, tech_name)
    assets = await db.execute(
        select(AssetType.category, AssetType.make, AssetType.capacity, AssetType.unit, SiteAsset.quantity)
        .join(SiteAsset, SiteAsset.asset_type_id == AssetType.id)
        .where(SiteAsset.site_id == site.id)
        .order_by(AssetType.category, AssetType.make, AssetType.capacity)
    )
    data["assets"] = [
        {"category": r.category, "make": r.make, "capacity": float(r.capacity) if r.capacity is not None else None,
         "unit": r.unit, "quantity": r.quantity}
        for r in assets
    ]
    return data


async def create_site(
    db: AsyncSession, group_id: UUID, org_id: UUID, data: SiteCreate
) -> dict:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    site = Site(
        group_id=group_id,
        org_id=org_id,
        name=data.name,
        code=data.code,
        state=data.state,
        district=data.district,
        latitude=data.latitude,
        longitude=data.longitude,
        site_type=data.site_type,
        metadata_=data.metadata,
    )
    db.add(site)
    await db.commit()
    await db.refresh(site)
    return _site_dict(site)


async def bulk_create_sites(
    db: AsyncSession, group_id: UUID, org_id: UUID, sites_data: list[SiteCreate]
) -> list[dict]:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")

    sites = []
    for data in sites_data:
        site = Site(
            group_id=group_id,
            org_id=org_id,
            name=data.name,
            code=data.code,
            state=data.state,
            district=data.district,
            latitude=data.latitude,
            longitude=data.longitude,
            site_type=data.site_type,
            metadata_=data.metadata,
        )
        db.add(site)
        sites.append(site)
    await db.commit()
    for site in sites:
        await db.refresh(site)
    return [_site_dict(s) for s in sites]


async def update_site(
    db: AsyncSession, site_id: UUID, org_id: UUID, data: SiteUpdate
) -> dict:
    result = await db.execute(
        select(Site).where(Site.id == site_id, Site.org_id == org_id)
    )
    site = result.scalar_one_or_none()
    if not site:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found")

    # Validate technician is a member of the site's group
    if data.technician_id is not None and site.group_id:
        result = await db.execute(
            select(GroupMember).where(
                GroupMember.group_id == site.group_id,
                GroupMember.user_id == data.technician_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Technician must be a member of the site's group.")

    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "metadata":
            site.metadata_ = value
        else:
            setattr(site, key, value)
    await db.commit()
    await db.refresh(site)

    # Resolve technician name
    tech_name = None
    if site.technician_id:
        result = await db.execute(select(User.name).where(User.id == site.technician_id))
        tech_name = result.scalar_one_or_none()
    return _site_dict(site, tech_name)


async def delete_site(db: AsyncSession, site_id: UUID, org_id: UUID) -> None:
    result = await db.execute(
        select(Site).where(Site.id == site_id, Site.org_id == org_id)
    )
    site = result.scalar_one_or_none()
    if not site:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found")
    await db.delete(site)
    await db.commit()


async def transfer_site(
    db: AsyncSession, site_id: UUID, org_id: UUID, data: SiteTransfer
) -> dict:
    result = await db.execute(
        select(Site).where(Site.id == site_id, Site.org_id == org_id)
    )
    site = result.scalar_one_or_none()
    if not site:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found")

    result = await db.execute(
        select(Group).where(Group.id == data.target_group_id, Group.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Target group not found")

    site.group_id = data.target_group_id
    await db.commit()
    await db.refresh(site)
    return _site_dict(site)
