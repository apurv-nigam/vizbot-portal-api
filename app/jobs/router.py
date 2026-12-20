import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import UserContext, get_user_context
from app.db import get_db
from app.jobs import service
from app.jobs.purge import purge_deleted_jobs
from app.jobs.schemas import (
    BulkJobCreate,
    JobCreate,
    JobResponse,
    JobsDelete,
    JobsDeleted,
    JobSubmitRequest,
    MyJobResponse,
    PaginatedResponse,
    ReassignRequest,
    ReworkRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _require_org(ctx: UserContext) -> UUID:
    if ctx.org_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No organization found.")
    return ctx.org_id


def _require_admin(ctx: UserContext) -> None:
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required.")


async def _purge_old_copies(db: AsyncSession, org_id: UUID) -> None:
    """Deleting jobs is also when copies past their keep-time are cleared for good.
    A problem here must never fail the delete the person asked for."""
    try:
        await purge_deleted_jobs(db, org_id)
    except Exception:
        logger.exception("Clearing old deleted jobs failed")
        await db.rollback()


# --- Admin job endpoints ---

@router.get("")
async def list_jobs(
    workflow_id: UUID | None = None,
    site_id: UUID | None = None,
    group_id: UUID | None = None,
    status: str | None = None,
    page: int = 1,
    limit: int = 50,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    if limit > 100:
        limit = 100
    if page < 1:
        page = 1
    return await service.list_jobs(db, org_id, ctx.user_id, ctx.role, workflow_id, site_id, status, group_id, page, limit)


@router.get("/stats")
async def get_job_stats(
    workflow_id: UUID | None = None,
    site_id: UUID | None = None,
    group_id: UUID | None = None,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.get_job_stats(db, org_id, ctx.user_id, ctx.role, workflow_id, site_id, group_id)


@router.post("", response_model=JobResponse, status_code=201)
async def create_job(
    data: JobCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.create_job(db, org_id, ctx.user_id, data)


@router.post("/bulk", response_model=list[JobResponse], status_code=201)
async def bulk_create_jobs(
    workflow_id: UUID,
    data: BulkJobCreate,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.bulk_create_jobs(db, org_id, ctx.user_id, data, workflow_id)


# --- Field worker endpoints ---

@router.get("/mine", response_model=list[MyJobResponse])
async def list_my_jobs(
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_my_jobs(db, ctx.user_id)


@router.post("/{job_id}/start", response_model=MyJobResponse)
async def start_job(
    job_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    """The assigned technician has started work: pending → in_progress."""
    return await service.start_job(db, job_id, ctx.user_id)


@router.post("/{job_id}/submit", response_model=MyJobResponse)
async def submit_job(
    job_id: UUID,
    data: JobSubmitRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    return await service.submit_job(db, job_id, ctx.user_id, data)


# --- Job detail + actions ---

@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    return await service.get_job(db, job_id, org_id, ctx.user_id, ctx.role)


@router.post("/bulk-delete", response_model=JobsDeleted)
async def delete_jobs(
    data: JobsDelete,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    deleted = await service.delete_jobs(db, org_id, ctx.user_id, data.job_ids)
    await _purge_old_copies(db, org_id)
    return {"deleted": deleted}


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    if not await service.delete_jobs(db, org_id, ctx.user_id, [job_id]):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    await _purge_old_copies(db, org_id)


@router.post("/{job_id}/review", response_model=JobResponse)
async def review_job(
    job_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.review_job(db, job_id, org_id, ctx.user_id)


@router.patch("/{job_id}/reassign", response_model=JobResponse)
async def reassign_job(
    job_id: UUID,
    data: ReassignRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.reassign_job(db, job_id, org_id, data)


@router.post("/{job_id}/rework", response_model=JobResponse)
async def rework_job(
    job_id: UUID,
    data: ReworkRequest,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.rework_job(db, job_id, org_id, data)


@router.post("/{job_id}/resend")
async def resend_job(
    job_id: UUID,
    ctx: UserContext = Depends(get_user_context),
    db: AsyncSession = Depends(get_db),
):
    org_id = _require_org(ctx)
    _require_admin(ctx)
    return await service.resend_job(db, job_id, org_id)
