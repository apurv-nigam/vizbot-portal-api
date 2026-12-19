from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(index=True)
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("groups.id"), index=True, default=None)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    asset_type: Mapped[str] = mapped_column(String(50), default="image")
    capture_config: Mapped[dict | None] = mapped_column(JSONB, default=None)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    group_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("groups.id", ondelete="SET NULL"), index=True, default=None
    )
    org_id: Mapped[UUID] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(255))
    code: Mapped[str | None] = mapped_column(String(100), default=None)
    state: Mapped[str | None] = mapped_column(String(255), default=None)
    district: Mapped[str | None] = mapped_column(String(255), default=None)
    latitude: Mapped[float | None] = mapped_column(Float, default=None)
    longitude: Mapped[float | None] = mapped_column(Float, default=None)
    site_type: Mapped[str | None] = mapped_column(String(50), default=None)
    technician_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True, default=None)
    address: Mapped[str | None] = mapped_column(Text, default=None)
    remarks: Mapped[str | None] = mapped_column(Text, default=None)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, default=None)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


class AssetType(Base):
    """Catalog of equipment models an organization tracks, e.g. "DG set, 15 kVA" or "Telecom rack, Startronix"."""

    __tablename__ = "asset_types"
    __table_args__ = (
        # NULL make/capacity must still count as equal, so the same model cannot be added twice.
        Index(
            "uq_asset_types_model", "org_id", "category",
            text("coalesce(make, '')"), text("coalesce(capacity, -1)"), text("coalesce(unit, '')"),
            unique=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(index=True)
    category: Mapped[str] = mapped_column(String(100))
    make: Mapped[str | None] = mapped_column(String(100), default=None)
    capacity: Mapped[float | None] = mapped_column(Numeric(10, 2), default=None)
    unit: Mapped[str | None] = mapped_column(String(20), default=None)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)


class SiteAsset(Base):
    """How many of one asset type a site has. A site has no row for a type it does not have."""

    __tablename__ = "site_assets"
    __table_args__ = (
        UniqueConstraint("site_id", "asset_type_id", name="uq_site_assets_site_type"),
        CheckConstraint("quantity > 0", name="ck_site_assets_quantity_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), index=True)
    asset_type_id: Mapped[UUID] = mapped_column(ForeignKey("asset_types.id", ondelete="RESTRICT"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workflow_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[UUID] = mapped_column(index=True)
    site_id: Mapped[UUID | None] = mapped_column(ForeignKey("sites.id"), index=True, default=None)
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50), default="pending")
    assigned_to: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    due_date: Mapped[datetime | None] = mapped_column(default=None)
    location: Mapped[str | None] = mapped_column(Text, default=None)
    instructions: Mapped[str | None] = mapped_column(Text, default=None)
    submissions: Mapped[dict | None] = mapped_column(JSONB, default=None)
    reviewed_at: Mapped[datetime | None] = mapped_column(default=None)
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), default=None)
    rework_comments: Mapped[dict | None] = mapped_column(JSONB, default=None)
    rework_count: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


class DeletedJob(Base):
    """A copy of each job taken at the moment it is deleted, so a mistaken delete can be put back by hand.
    Photos stay in storage; the copy still holds their keys."""

    __tablename__ = "deleted_jobs"

    id: Mapped[UUID] = mapped_column(primary_key=True)  # the job's own id
    org_id: Mapped[UUID] = mapped_column(index=True)
    title: Mapped[str] = mapped_column(String(255))
    data: Mapped[dict] = mapped_column(JSONB)  # the whole jobs row
    deleted_by: Mapped[UUID] = mapped_column()
    deleted_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
