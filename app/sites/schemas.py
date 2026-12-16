from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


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
    asset_type_id: UUID | None = None
    category: str
    make: str | None = None
    capacity: float | None = None
    unit: str | None = None
    quantity: int


class AssetTypeCreate(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    make: str | None = Field(default=None, max_length=100)
    capacity: float | None = Field(default=None, ge=0, lt=100_000_000)
    unit: str | None = Field(default=None, max_length=20)


class AssetTypeResponse(BaseModel):
    id: UUID
    category: str
    make: str | None = None
    capacity: float | None = None
    unit: str | None = None
    # How many sites have this equipment; it can only be deleted when this is 0.
    site_count: int = 0


class SiteInventoryItem(BaseModel):
    asset_type_id: UUID
    quantity: int = Field(ge=1, le=100_000)


class SiteInventoryUpdate(BaseModel):
    """The full equipment list of a site, picked from the organization's equipment list.
    Items left out are removed from the site."""
    items: list[SiteInventoryItem] = Field(max_length=200)
    # Saved together with the list when sent; left alone when omitted.
    address: str | None = None
    remarks: str | None = None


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
