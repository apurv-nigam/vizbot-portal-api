# app/annotations/models.py
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from uuid import UUID, uuid4
from app.db import Base


class Annotation(Base):
    __tablename__ = "annotations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    image_id: Mapped[UUID] = mapped_column(
        ForeignKey("images.id", ondelete="CASCADE"), index=True)
    org_id: Mapped[UUID] = mapped_column(index=True)
    # e.g. "car", "person", "building"
    label: Mapped[str] = mapped_column(String(255))
    annotation_type: Mapped[str] = mapped_column(
        String(50))                  # bbox | polygon | keypoint
    # flexible shape data:
    data: Mapped[dict] = mapped_column(JSONB)
    # bbox:     {"x": 10, "y": 20, "width": 100, "height": 50}
    # polygon:  {"points": [[x1,y1], [x2,y2], ...]}
    # keypoint: {"points": [[x1,y1], [x2,y2], ...], "skeleton": [...]}
    created_by: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow)
