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
    name: str | None = None
    code: str | None = None
    state: str | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    site_type: str | None = None
    technician_id: UUID | None = None
    metadata: dict[str, Any] | None = None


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
    metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SiteTransfer(BaseModel):
    target_group_id: UUID
