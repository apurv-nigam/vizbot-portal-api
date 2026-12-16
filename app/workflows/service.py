from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.workflows.models import Job, Workflow
from app.workflows.schemas import WorkflowCreate, WorkflowUpdate


# --- Workflow service ---

async def list_workflows(
    db: AsyncSession, org_id: UUID, project_id: UUID | None = None
) -> list[dict]:
    job_count_subq = (
        select(Job.workflow_id, func.count(Job.id).label("job_count"))
        .where(Job.org_id == org_id)
        .group_by(Job.workflow_id)
        .subquery()
    )

    query = (
        select(Workflow, job_count_subq.c.job_count)
        .outerjoin(job_count_subq, Workflow.id == job_count_subq.c.workflow_id)
        .where(Workflow.org_id == org_id)
    )
    if project_id:
        query = query.where(Workflow.project_id == project_id)

    result = await db.execute(query.order_by(Workflow.created_at.desc()))

    workflows = []
    for wf, job_count in result.all():
        config = wf.capture_config or {}
        task_count = len(config.get("tasks", []))
        workflows.append({
            "id": wf.id,
            "org_id": wf.org_id,
            "project_id": wf.project_id,
            "name": wf.name,
            "description": wf.description,
            "asset_type": wf.asset_type,
            "capture_config": wf.capture_config,
            "created_by": wf.created_by,
            "created_at": wf.created_at,
            "updated_at": wf.updated_at,
            "job_count": job_count or 0,
            "task_count": task_count,
        })
    return workflows


async def get_workflow(
    db: AsyncSession, workflow_id: UUID, org_id: UUID | None = None, user_id: UUID | None = None
) -> dict:
    wf = None
    if org_id:
        result = await db.execute(
            select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
        )
        wf = result.scalar_one_or_none()

    if not wf and user_id:
        result = await db.execute(
            select(Workflow)
            .join(Job, Job.workflow_id == Workflow.id)
            .where(Workflow.id == workflow_id, Job.assigned_to == user_id)
            .limit(1)
        )
        wf = result.scalar_one_or_none()

    if not wf:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")

    result = await db.execute(
        select(func.count(Job.id)).where(
            Job.workflow_id == workflow_id, Job.org_id == wf.org_id
        )
    )
    job_count = result.scalar() or 0
    config = wf.capture_config or {}
    task_count = len(config.get("tasks", []))

    return {
        "id": wf.id,
        "org_id": wf.org_id,
        "project_id": wf.project_id,
        "name": wf.name,
        "description": wf.description,
        "asset_type": wf.asset_type,
        "capture_config": wf.capture_config,
        "created_by": wf.created_by,
        "created_at": wf.created_at,
        "updated_at": wf.updated_at,
        "job_count": job_count,
        "task_count": task_count,
    }


async def create_workflow(
    db: AsyncSession, data: WorkflowCreate, org_id: UUID, user_id: UUID
) -> dict:
    wf = Workflow(
        org_id=org_id,
        project_id=data.project_id,
        name=data.name,
        description=data.description,
        asset_type=data.asset_type,
        created_by=user_id,
    )
    db.add(wf)
    await db.commit()
    await db.refresh(wf)
    return {
        **{c.key: getattr(wf, c.key) for c in Workflow.__table__.columns},
        "job_count": 0,
        "task_count": 0,
    }


async def update_workflow(
    db: AsyncSession, workflow_id: UUID, data: WorkflowUpdate, org_id: UUID
) -> dict:
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(wf, key, value)

    await db.commit()
    await db.refresh(wf)
    return await get_workflow(db, workflow_id, org_id)


async def delete_workflow(db: AsyncSession, workflow_id: UUID, org_id: UUID) -> None:
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")
    await db.delete(wf)
    await db.commit()
