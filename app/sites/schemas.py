from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class SiteCreate(BaseModel):
    name: str
    code: str | None = None
    state: str | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    site_type: str | None = None
    metadata: dict[str, Any] | None = None


class SiteUpdate(BaseModel):
    address: str | None = None
    remarks: str | None = None
    name: str | None = None
    code: str | None = None
    state: str | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    site_type: str | None = None
    technician_id: UUID | None = None
    metadata: dict[str, Any] | None = None


class SiteAssetItem(BaseModel):
    category: str
    make: str | None = None
    capacity: float | None = None
    unit: str | None = None
    quantity: int


class SiteResponse(BaseModel):
    id: UUID
    group_id: UUID | None = None
    org_id: UUID
    name: str
    code: str | None
    state: str | None
    district: str | None
    latitude: float | None
    longitude: float | None
    site_type: str | None
    technician_id: UUID | None = None
    technician_name: str | None = None
    address: str | None = None
    remarks: str | None = None
    metadata: dict[str, Any] | None = None
    # Equipment at the site. Only filled when one site is fetched, not in lists.
    assets: list[SiteAssetItem] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SiteTransfer(BaseModel):
    target_group_id: UUID
