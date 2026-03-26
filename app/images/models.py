# app/images/models.py
from sqlalchemy import String, Integer, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from uuid import UUID, uuid4
from app.db import Base


class Image(Base):
    __tablename__ = "images"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workflow_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    # denormalised for fast tenant queries
    org_id: Mapped[UUID] = mapped_column(index=True)
    filename: Mapped[str] = mapped_column(String(500))
    s3_key: Mapped[str] = mapped_column(
        String(1000))                         # S3 object key
    width: Mapped[int | None] = mapped_column(Integer, default=None)
    height: Mapped[int | None] = mapped_column(Integer, default=None)
    mime_type: Mapped[str | None] = mapped_column(String(100), default=None)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, default=None)
    # uploaded | processing | ready
    status: Mapped[str] = mapped_column(String(50), default="uploaded")
    uploaded_by: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
