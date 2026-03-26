import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.annotations.models import Annotation
from app.annotations.schemas import AnnotationCreate, AnnotationUpdate


async def list_annotations(db: AsyncSession, image_id: uuid.UUID) -> list[Annotation]:
    result = await db.execute(select(Annotation).where(Annotation.image_id == image_id))
    return list(result.scalars().all())


async def get_annotation(db: AsyncSession, annotation_id: uuid.UUID, user_id: str) -> Annotation:
    result = await db.execute(
        select(Annotation).where(Annotation.id == annotation_id, Annotation.created_by == user_id)
    )
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Annotation not found")
    return annotation


async def create_annotation(
    db: AsyncSession, data: AnnotationCreate, org_id: uuid.UUID, user_id: str
) -> Annotation:
    annotation = Annotation(**data.model_dump(), org_id=org_id, created_by=user_id)
    db.add(annotation)
    await db.commit()
    await db.refresh(annotation)
    return annotation


async def update_annotation(
    db: AsyncSession, annotation_id: uuid.UUID, data: AnnotationUpdate, user_id: str
) -> Annotation:
    annotation = await get_annotation(db, annotation_id, user_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(annotation, key, value)
    await db.commit()
    await db.refresh(annotation)
    return annotation


async def delete_annotation(db: AsyncSession, annotation_id: uuid.UUID, user_id: str) -> None:
    annotation = await get_annotation(db, annotation_id, user_id)
    await db.delete(annotation)
    await db.commit()
