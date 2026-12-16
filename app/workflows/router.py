from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_user_context
from app.db import get_db
from app.workflows import service
from app.workflows.schemas import WorkflowCreate, WorkflowResponse, WorkflowUpdate

router = APIRouter(prefix="/workflows", tags=["workflows"])


def _require_org(ctx: UserContext) -> UUID:
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    return ctx.org_id


def _require_admin(ctx: UserContext) -> None:
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")


@router.get("", response_model=list[WorkflowResponse])
async def list_workflows(
    project_id: UUID | None = None,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.list_workflows(db, org_id, project_id)


@router.post("", response_model=WorkflowResponse, status_code=201)
async def create_workflow(
    data: WorkflowCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.create_workflow(db, data, org_id, ctx.user_id)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    return await service.get_workflow(db, workflow_id, ctx.org_id, user_id=ctx.user_id)


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: UUID,
    data: WorkflowUpdate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.update_workflow(db, workflow_id, data, org_id)


@router.delete("/{workflow_id}", status_code=204)
async def delete_workflow(
    workflow_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    await service.delete_workflow(db, workflow_id, org_id)
