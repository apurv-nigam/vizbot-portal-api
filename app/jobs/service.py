import asyncio
import logging
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import or_

from app.workflows.models import DeletedJob, Job, Workflow, Site
from app.groups.models import Group, GroupMember
from app.jobs.schemas import BulkJobCreate, JobCreate, JobSubmitRequest, ReassignRequest, ReworkRequest
from app.users.models import OrgMember, User
from app.scoping import get_visible_group_ids, get_admin_group_ids
from app.config import get_settings
from app.email.service import send_job_created_emails, send_job_submitted_email

logger = logging.getLogger(__name__)


async def _site_in_visible_groups(db: AsyncSession, site_id: UUID, visible_group_ids: list[UUID]) -> bool:
    result = await db.execute(
        select(Site.group_id).where(Site.id == site_id)
    )
    group_id = result.scalar_one_or_none()
    return group_id is not None and group_id in visible_group_ids


async def _validate_assignee_in_site_group(db: AsyncSession, assigned_to: UUID, site_id: UUID | None) -> None:
    """Validate that the assignee is a member of the site's group."""
    if not site_id:
        return  # no site = no group check

    result = await db.execute(
        select(Site.group_id).where(Site.id == site_id)
    )
    group_id = result.scalar_one_or_none()
    if not group_id:
        return  # site has no group (unassigned)

    result = await db.execute(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == assigned_to,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Assignee must be a member of the site's group.",
        )


# --- Job service ---

async def list_jobs(
    db: AsyncSession, org_id: UUID,
    user_id: UUID, role: str,
    workflow_id: UUID | None = None, site_id: UUID | None = None,
    status_filter: str | None = None, group_id: UUID | None = None,
    page: int = 1, limit: int = 50,
) -> dict:
    base_query = (
        select(Job, User, Site.name)
        .join(User, Job.assigned_to == User.id)
        .outerjoin(Site, Job.site_id == Site.id)
        .where(Job.org_id == org_id)
    )

    # Scope by group membership (tiered)
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if not visible:
            base_query = base_query.where(Job.assigned_to == user_id)
        else:
            admin_groups = await get_admin_group_ids(db, user_id, org_id)
            if admin_groups:
                admin_site_subq = select(Site.id).where(Site.group_id.in_(admin_groups)).scalar_subquery()
                base_query = base_query.where(
                    or_(
                        Job.site_id.in_(admin_site_subq),
                        Job.assigned_to == user_id,
                    )
                )
            else:
                base_query = base_query.where(Job.assigned_to == user_id)

    if workflow_id:
        base_query = base_query.where(Job.workflow_id == workflow_id)
    if site_id:
        base_query = base_query.where(Job.site_id == site_id)
    if status_filter:
        base_query = base_query.where(Job.status == status_filter)
    if group_id:
        from app.scoping import get_all_groups_info, expand_descendants
        all_groups = await get_all_groups_info(db, org_id)
        descendant_ids = expand_descendants([group_id], all_groups)
        base_query = base_query.where(Site.group_id.in_(descendant_ids))

    # Count total
    from sqlalchemy import func as sqla_func
    count_query = select(sqla_func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Paginate
    offset = (page - 1) * limit
    result = await db.execute(
        base_query.order_by(Job.created_at.desc()).offset(offset).limit(limit)
    )
    items = [
        {
            **{c.key: getattr(job, c.key) for c in Job.__table__.columns},
            "site_name": site_name,
            "assigned_to_name": user.name,
            "assigned_to_email": user.email,
        }
        for job, user, site_name in result.all()
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "has_more": (page * limit) < total,
    }


async def get_job_stats(
    db: AsyncSession, org_id: UUID,
    user_id: UUID, role: str,
    workflow_id: UUID | None = None, site_id: UUID | None = None,
    group_id: UUID | None = None,
) -> dict:
    """Aggregated job stats for charts — grouped by month and status."""
    from sqlalchemy import extract, cast, String

    base_query = (
        select(Job)
        .outerjoin(Site, Job.site_id == Site.id)
        .where(Job.org_id == org_id)
    )

    # Scope by group membership (same as list_jobs)
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if not visible:
            return {"by_month": [], "by_status": {}, "total": 0}
        else:
            admin_groups = await get_admin_group_ids(db, user_id, org_id)
            if admin_groups:
                admin_site_subq = select(Site.id).where(Site.group_id.in_(admin_groups)).scalar_subquery()
                base_query = base_query.where(
                    or_(Job.site_id.in_(admin_site_subq), Job.assigned_to == user_id)
                )
            else:
                base_query = base_query.where(Job.assigned_to == user_id)

    if workflow_id:
        base_query = base_query.where(Job.workflow_id == workflow_id)
    if site_id:
        base_query = base_query.where(Job.site_id == site_id)
    if group_id:
        from app.scoping import get_all_groups_info, expand_descendants
        all_groups = await get_all_groups_info(db, org_id)
        descendant_ids = expand_descendants([group_id], all_groups)
        base_query = base_query.where(Site.group_id.in_(descendant_ids))

    # By month + status
    month_expr = func.to_char(Job.created_at, 'YYYY-MM')
    month_query = (
        select(month_expr.label("month"), Job.status, func.count(Job.id).label("count"))
        .outerjoin(Site, Job.site_id == Site.id)
        .where(Job.org_id == org_id)
    )

    # Re-apply all the same filters to the month query
    if visible is not None:
        if not visible:
            month_query = month_query.where(False)
        else:
            admin_groups_2 = await get_admin_group_ids(db, user_id, org_id)
            if admin_groups_2:
                admin_site_subq_2 = select(Site.id).where(Site.group_id.in_(admin_groups_2)).scalar_subquery()
                month_query = month_query.where(
                    or_(Job.site_id.in_(admin_site_subq_2), Job.assigned_to == user_id)
                )
            else:
                month_query = month_query.where(Job.assigned_to == user_id)
    if workflow_id:
        month_query = month_query.where(Job.workflow_id == workflow_id)
    if site_id:
        month_query = month_query.where(Job.site_id == site_id)
    if group_id:
        month_query = month_query.where(Site.group_id.in_(descendant_ids))

    month_query = month_query.group_by("month", Job.status).order_by("month")
    result = await db.execute(month_query)
    rows = result.all()

    # Build by_month structure
    months_dict = {}
    status_totals = {}
    for month, job_status, count in rows:
        if month not in months_dict:
            months_dict[month] = {"month": month, "pending": 0, "in_progress": 0, "submitted": 0, "reviewed": 0}
        months_dict[month][job_status] = count
        status_totals[job_status] = status_totals.get(job_status, 0) + count

    total = sum(status_totals.values())

    return {
        "by_month": list(months_dict.values()),
        "by_status": {
            "pending": status_totals.get("pending", 0),
            "in_progress": status_totals.get("in_progress", 0),
            "submitted": status_totals.get("submitted", 0),
            "reviewed": status_totals.get("reviewed", 0),
        },
        "total": total,
    }


async def get_job(db: AsyncSession, job_id: UUID, org_id: UUID, user_id: UUID, role: str) -> dict:
    result = await db.execute(
        select(Job, User, Site.name, Workflow.capture_config, Site.metadata_, Site.site_type)
        .join(User, Job.assigned_to == User.id)
        .join(Workflow, Job.workflow_id == Workflow.id)
        .outerjoin(Site, Job.site_id == Site.id)
        .where(Job.id == job_id, Job.org_id == org_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    job, user, site_name, capture_config, site_metadata, site_type = row

    # Scope check
    visible = await get_visible_group_ids(db, user_id, org_id, role)
    if visible is not None:
        if job.assigned_to == user_id:
            pass  # always see own jobs
        else:
            # Check if user is admin for the job's site's group
            admin_groups = await get_admin_group_ids(db, user_id, org_id)
            site_in_admin = job.site_id and await _site_in_visible_groups(db, job.site_id, admin_groups)
            if not site_in_admin:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this job.")

    from app.images.service import resolve_submission_images
    data = {c.key: getattr(job, c.key) for c in Job.__table__.columns}
    data["submissions"] = resolve_submission_images(data.get("submissions"))
    data["site_name"] = site_name
    data["assigned_to_name"] = user.name
    data["assigned_to_email"] = user.email
    from app.jobs.expand import expand_repeated_tasks
    site_opcos = (site_metadata or {}).get("opcos") if isinstance(site_metadata, dict) else None
    data["capture_config"] = expand_repeated_tasks(capture_config, site_opcos, job.submissions, job.status, site_type)
    return data


async def create_job(
    db: AsyncSession, org_id: UUID, user_id: UUID, data: JobCreate,
) -> dict:
    result = await db.execute(
        select(Workflow).where(Workflow.id == data.workflow_id, Workflow.org_id == org_id)
    )
    workflow = result.scalar_one_or_none()
    if workflow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")

    site = None
    site_name = None
    if data.site_id:
        result = await db.execute(
            select(Site).where(Site.id == data.site_id, Site.org_id == org_id)
        )
        site = result.scalar_one_or_none()
        if site is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found")
        site_name = site.name

    # Validate assignee is in the site's group
    await _validate_assignee_in_site_group(db, data.assigned_to, data.site_id)

    job = Job(
        workflow_id=data.workflow_id,
        org_id=org_id,
        site_id=data.site_id,
        title=data.title,
        assigned_to=data.assigned_to,
        due_date=data.due_date,
        location=data.location,
        instructions=data.instructions,
        created_by=user_id,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    result = await db.execute(select(User).where(User.id == job.assigned_to))
    user = result.scalar_one()

    await _email_job_created(db, job, workflow, site, user)

    return {
        **{c.key: getattr(job, c.key) for c in Job.__table__.columns},
        "site_name": site_name,
        "assigned_to_name": user.name,
        "assigned_to_email": user.email,
    }


async def _project_of(db: AsyncSession, group_id: UUID | None) -> Group | None:
    """The top-level group (the project) that this group sits in."""
    group = None
    seen = set()
    while group_id and group_id not in seen:
        seen.add(group_id)
        group = (await db.execute(select(Group).where(Group.id == group_id))).scalar_one_or_none()
        if group is None:
            return None
        group_id = group.parent_id
    return group


async def _job_people(db: AsyncSession, job: Job, site: Site | None, technician_id: UUID):
    """Who to tell about a job: the project manager, and the job's creator if someone else.

    Returns (managers as [{"email", "name"}], creator User or None, link to the job in the portal).
    The technician is never in the managers list.
    """
    project = await _project_of(db, site.group_id) if site else None
    ids = [i for i in {project.manager_id if project else None, job.created_by} if i]
    people = {u.id: u for u in (await db.execute(select(User).where(User.id.in_(ids)))).scalars()} if ids else {}
    managers = [
        {"email": u.email, "name": u.name or u.email}
        for u in people.values()
        if u.email and u.id != technician_id
    ]
    frontend = get_settings().frontend_url
    job_url = f"{frontend}/projects/{project.id}/jobs/{job.id}" if project else frontend
    return managers, people.get(job.created_by), job_url


def _site_label(site: Site | None) -> str | None:
    if not site:
        return None
    return f"{site.name} ({site.code})" if site.code else site.name


def _day(d: datetime | None) -> str | None:
    return f"{d.day} {d.strftime('%b %Y')}" if d else None


async def _email_job_created(db: AsyncSession, job: Job, workflow: Workflow, site: Site | None, technician: User):
    """Email the technician and the managers about a new job.

    The job is already saved, so a failure here is logged and never fails the request.
    """
    try:
        managers, creator, job_url = await _job_people(db, job, site, technician.id)
        await asyncio.to_thread(
            send_job_created_emails,
            technician={"email": technician.email, "name": technician.name or technician.email},
            managers=managers,
            site=_site_label(site),
            task=workflow.name,
            due=_day(job.due_date),
            instructions=job.instructions,
            created_by=(creator.name or creator.email) if creator else "Your manager",
            job_url=job_url,
        )
    except Exception:
        logger.exception("Could not send the emails for new job %s", job.id)


async def _email_job_submitted(db: AsyncSession, job: Job, workflow: Workflow):
    """Email the managers that the technician has submitted the job. Never fails the request."""
    try:
        site = (await db.execute(select(Site).where(Site.id == job.site_id))).scalar_one_or_none() if job.site_id else None
        technician = (await db.execute(select(User).where(User.id == job.assigned_to))).scalar_one()
        managers, _, job_url = await _job_people(db, job, site, technician.id)
        if not managers:
            return
        await asyncio.to_thread(
            send_job_submitted_email,
            managers=managers,
            technician=technician.name or technician.email,
            site=_site_label(site),
            task=workflow.name,
            due=_day(job.due_date),
            job_url=job_url,
        )
    except Exception:
        logger.exception("Could not send the submitted email for job %s", job.id)


async def bulk_create_jobs(
    db: AsyncSession, org_id: UUID, user_id: UUID, data: BulkJobCreate, workflow_id: UUID,
) -> list[dict]:
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workflow not found")

    query = select(Site).where(Site.group_id == data.group_id, Site.org_id == org_id)
    if data.site_ids:
        query = query.where(Site.id.in_(data.site_ids))
    result = await db.execute(query.order_by(Site.name))
    sites = result.scalars().all()
    if not sites:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No sites found in group")

    result = await db.execute(select(User).where(User.id == data.assigned_to))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Assigned user not found")

    # Validate assignee is a member of the target group
    result = await db.execute(
        select(GroupMember).where(
            GroupMember.group_id == data.group_id,
            GroupMember.user_id == data.assigned_to,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Assignee must be a member of the target group.")

    jobs = []
    for site in sites:
        job = Job(
            workflow_id=workflow_id,
            org_id=org_id,
            site_id=site.id,
            title=f"{site.name} ({site.code})" if site.code else site.name,
            assigned_to=data.assigned_to,
            due_date=data.due_date,
            location=f"{site.latitude},{site.longitude}" if site.latitude else None,
            instructions=data.instructions,
            created_by=user_id,
        )
        db.add(job)
        jobs.append((job, site))
    await db.commit()
    for job, _ in jobs:
        await db.refresh(job)

    return [
        {
            **{c.key: getattr(job, c.key) for c in Job.__table__.columns},
            "site_name": site.name,
            "assigned_to_name": user.name,
            "assigned_to_email": user.email,
        }
        for job, site in jobs
    ]


# --- Job actions ---

async def _get_job_for_action(
    db: AsyncSession, job_id: UUID, org_id: UUID
) -> tuple[Job, User]:
    result = await db.execute(
        select(Job, User)
        .join(User, Job.assigned_to == User.id)
        .where(Job.id == job_id, Job.org_id == org_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return row


def _job_response_dict(job: Job, user: User) -> dict:
    from app.images.service import resolve_submission_images
    data = {c.key: getattr(job, c.key) for c in Job.__table__.columns}
    data["submissions"] = resolve_submission_images(data.get("submissions"))
    data["assigned_to_name"] = user.name
    data["assigned_to_email"] = user.email
    return data


async def review_job(
    db: AsyncSession, job_id: UUID, org_id: UUID, reviewer_id: UUID
) -> dict:
    job, user = await _get_job_for_action(db, job_id, org_id)
    if job.status != "submitted":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only submitted jobs can be reviewed.")
    job.status = "reviewed"
    job.reviewed_at = datetime.utcnow()
    job.reviewed_by = reviewer_id
    await db.commit()
    await db.refresh(job)
    return _job_response_dict(job, user)


async def reassign_job(
    db: AsyncSession, job_id: UUID, org_id: UUID, data: ReassignRequest
) -> dict:
    job, _ = await _get_job_for_action(db, job_id, org_id)
    if job.status != "pending":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only pending jobs can be reassigned.")
    result = await db.execute(
        select(OrgMember).where(OrgMember.org_id == org_id, OrgMember.user_id == data.assigned_to)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User does not belong to this organization.")
    # Validate assignee is in the site's group
    await _validate_assignee_in_site_group(db, data.assigned_to, job.site_id)
    job.assigned_to = data.assigned_to
    await db.commit()
    await db.refresh(job)
    result = await db.execute(select(User).where(User.id == job.assigned_to))
    new_user = result.scalar_one()
    return _job_response_dict(job, new_user)


async def rework_job(
    db: AsyncSession, job_id: UUID, org_id: UUID, data: ReworkRequest
) -> dict:
    job, user = await _get_job_for_action(db, job_id, org_id)
    if job.status != "submitted":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only submitted jobs can be sent for rework.")
    job.status = "in_progress"
    job.rework_comments = data.comments
    job.rework_count = (job.rework_count or 0) + 1
    await db.commit()
    await db.refresh(job)
    return _job_response_dict(job, user)


async def resend_job(db: AsyncSession, job_id: UUID, org_id: UUID) -> dict:
    job, _ = await _get_job_for_action(db, job_id, org_id)
    if job.status != "pending":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only pending jobs can receive reminders.")
    return {"message": "Notification sent"}


# --- Field worker ---

def _my_job_dict(job: Job, wf: Workflow) -> dict:
    from app.images.service import resolve_submission_images
    return {
        "id": job.id,
        "workflow_id": job.workflow_id,
        "workflow_name": wf.name,
        "org_id": job.org_id,
        "title": job.title,
        "status": job.status,
        "assigned_to": job.assigned_to,
        "due_date": job.due_date,
        "location": job.location,
        "instructions": job.instructions,
        "submissions": resolve_submission_images(job.submissions),
        "rework_comments": job.rework_comments,
        "rework_count": job.rework_count,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }


async def list_my_jobs(db: AsyncSession, user_id: UUID) -> list[dict]:
    result = await db.execute(
        select(Job, Workflow)
        .join(Workflow, Job.workflow_id == Workflow.id)
        .where(Job.assigned_to == user_id)
        .order_by(Job.created_at.desc())
    )
    return [_my_job_dict(job, wf) for job, wf in result.all()]


async def get_my_job(db: AsyncSession, job_id: UUID, user_id: UUID) -> dict:
    result = await db.execute(
        select(Job, Workflow)
        .join(Workflow, Job.workflow_id == Workflow.id)
        .where(Job.id == job_id, Job.assigned_to == user_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    job, wf = row
    return _my_job_dict(job, wf)


async def start_job(db: AsyncSession, job_id: UUID, user_id: UUID) -> dict:
    """Mark a job as started by its assigned technician (pending → in_progress).

    Safe to call more than once: a job that has already started or been submitted
    is returned unchanged, so the field app can retry it after being offline.
    """
    result = await db.execute(
        select(Job, Workflow)
        .join(Workflow, Job.workflow_id == Workflow.id)
        .where(Job.id == job_id, Job.assigned_to == user_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    job, wf = row

    if job.status == "pending":
        job.status = "in_progress"
        await db.commit()
        await db.refresh(job)
    return _my_job_dict(job, wf)


async def submit_job(
    db: AsyncSession, job_id: UUID, user_id: UUID, data: JobSubmitRequest
) -> dict:
    result = await db.execute(
        select(Job, Workflow)
        .join(Workflow, Job.workflow_id == Workflow.id)
        .where(Job.id == job_id, Job.assigned_to == user_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    job, wf = row

    if job.status not in ("pending", "in_progress"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Job has already been submitted.")

    job.submissions = data.submissions
    job.status = "submitted"
    await db.commit()
    await db.refresh(job)
    await _email_job_submitted(db, job, wf)
    return _my_job_dict(job, wf)


async def delete_jobs(db: AsyncSession, org_id: UUID, user_id: UUID, job_ids: list[UUID]) -> int:
    """Delete the given jobs of this organization and return how many were deleted.

    A copy of each job (answers included) is kept in deleted_jobs first, and photos are left in
    storage, so a job deleted by mistake can still be put back by hand. Ids that are not jobs of
    this organization are ignored.
    """
    jobs = (await db.execute(
        select(Job).where(Job.org_id == org_id, Job.id.in_(set(job_ids)))
    )).scalars().all()
    for job in jobs:
        row = {c.key: getattr(job, c.key) for c in Job.__table__.columns}
        db.add(DeletedJob(id=job.id, org_id=org_id, title=job.title, data=jsonable_encoder(row), deleted_by=user_id))
        await db.delete(job)
    await db.commit()
    return len(jobs)
