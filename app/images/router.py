import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_user_context, UserContext
from app.db import get_db
from app.images import service
from app.images.schemas import ImageResponse, PresignedUploadResponse

router = APIRouter(prefix="/workflows/{workflow_id}/images", tags=["images"])


@router.get("", response_model=list[ImageResponse])
async def list_images(
    workflow_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx: UserContext = Depends(get_user_context),
):
    return await service.list_images(db, workflow_id, ctx.org_id, ctx.user_id)


@router.post("/upload", response_model=PresignedUploadResponse, status_code=201)
async def upload_image(
    workflow_id: uuid.UUID,
    filename: str,
    db: AsyncSession = Depends(get_db),
    ctx: UserContext = Depends(get_user_context),
):
    return await service.create_presigned_upload(db, workflow_id, filename, ctx.org_id, ctx.user_id, ctx.auth0_id)
