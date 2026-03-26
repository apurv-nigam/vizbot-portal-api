import uuid
from datetime import datetime

from pydantic import BaseModel


class ImageResponse(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    org_id: uuid.UUID
    filename: str
    s3_key: str
    width: int | None
    height: int | None
    mime_type: str | None
    file_size_bytes: int | None
    status: str
    uploaded_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PresignedUploadResponse(BaseModel):
    upload_url: str
    s3_key: str
    image_id: uuid.UUID
