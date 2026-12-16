import uuid

import boto3
from botocore.config import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.images.models import Image
from app.workflows.service import get_workflow


_s3_client = None


def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        settings = get_settings()
        session = boto3.Session(
            profile_name=settings.aws_profile or None,
            region_name=settings.aws_region,
        )
        _s3_client = session.client("s3", config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
    return _s3_client


def generate_view_url(s3_key: str, expires_in: int = 3600) -> str:
    """Generate a presigned GET URL for viewing an image."""
    settings = get_settings()
    s3 = _get_s3_client()
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": s3_key},
        ExpiresIn=expires_in,
    )


def resolve_submission_images(submissions: dict | None) -> dict | None:
    """Walk submissions and replace S3 keys with presigned GET URLs."""
    if not submissions:
        return submissions

    resolved = {}
    for task_id, fields in submissions.items():
        resolved[task_id] = {}
        for field_id, value in fields.items():
            if isinstance(value, list) and all(isinstance(v, str) and v.startswith("projects/") for v in value):
                resolved[task_id][field_id] = [generate_view_url(key) for key in value]
            else:
                resolved[task_id][field_id] = value
    return resolved


async def list_images(db: AsyncSession, workflow_id: uuid.UUID, org_id: uuid.UUID, user_id: uuid.UUID = None) -> list[Image]:
    await get_workflow(db, workflow_id, org_id, user_id=user_id)
    result = await db.execute(select(Image).where(Image.workflow_id == workflow_id))
    return list(result.scalars().all())


async def create_presigned_upload(
    db: AsyncSession, workflow_id: uuid.UUID, filename: str, org_id: uuid.UUID, user_id: uuid.UUID, uploaded_by: str
) -> dict:
    wf = await get_workflow(db, workflow_id, org_id, user_id=user_id)

    settings = get_settings()
    image_id = uuid.uuid4()
    s3_key = f"projects/{workflow_id}/images/{image_id}/{filename}"  # keep S3 path for backward compat

    image = Image(
        id=image_id,
        workflow_id=workflow_id,
        org_id=wf["org_id"],
        filename=filename,
        s3_key=s3_key,
        uploaded_by=uploaded_by,
    )
    db.add(image)
    await db.commit()
    await db.refresh(image)

    s3 = _get_s3_client()
    upload_url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.s3_bucket, "Key": s3_key},
        ExpiresIn=3600,
    )

    return {"upload_url": upload_url, "s3_key": s3_key, "image_id": image_id}
