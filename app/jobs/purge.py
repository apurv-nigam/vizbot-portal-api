"""Final clean-up of deleted jobs.

Deleting a job only moves it to deleted_jobs, so a mistake can be undone. Once a copy is older
than RETENTION_DAYS, this removes the job's photos from storage and then the copy itself.
A photo is kept if any other job, or any other saved copy, still uses it.
"""
import logging
import re
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import bindparam, delete, select, text
from sqlalchemy.dialects.postgresql import ARRAY, TEXT, UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.images.models import Image
from app.workflows.models import DeletedJob

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30
# How many copies one run clears, so it stays quick inside a web request.
BATCH = 25

_UUID = r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}"
# Only keys of this exact shape are ever removed from storage: projects/<workflow>/images/<image>/<file>
_PHOTO_KEY = re.compile(rf"^projects/{_UUID}/images/({_UUID})/[^/]+$")
# The same shape inside a JSON document, for finding which images are still referenced.
_PHOTO_IN_JSON = rf"projects/{_UUID}/images/({_UUID})/"


def photo_keys(submissions) -> dict[str, str]:
    """Every photo key in a job's answers, as {image id (lower case): storage key}."""
    found: dict[str, str] = {}

    def walk(value):
        if isinstance(value, str):
            m = _PHOTO_KEY.match(value)
            if m:
                found[m.group(1).lower()] = value
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(submissions)
    return found


async def images_still_used(db: AsyncSession, image_ids: list[str], skip_copies: list[UUID]) -> set[str]:
    """Which of these image ids are referenced by a live job, or by a saved copy other than `skip_copies`."""
    if not image_ids:
        return set()
    used: set[str] = set()
    live = text(
        "select distinct lower(m[1]) from jobs j "
        "cross join lateral regexp_matches(j.submissions::text, :pattern, 'g') as m "
        "where j.submissions is not null and lower(m[1]) = any(:ids)"
    ).bindparams(bindparam("ids", type_=ARRAY(TEXT)))
    used.update((await db.execute(live, {"pattern": _PHOTO_IN_JSON, "ids": image_ids})).scalars())
    copies = text(
        "select distinct lower(m[1]) from deleted_jobs d "
        "cross join lateral regexp_matches(d.data::text, :pattern, 'g') as m "
        "where d.id <> all(:skip) and lower(m[1]) = any(:ids)"
    ).bindparams(bindparam("ids", type_=ARRAY(TEXT)), bindparam("skip", type_=ARRAY(PG_UUID(as_uuid=True))))
    used.update((await db.execute(copies, {"pattern": _PHOTO_IN_JSON, "ids": image_ids, "skip": skip_copies})).scalars())
    return used


def _remove_from_storage(keys: list[str]) -> set[str]:
    """Delete these objects from the photo bucket. Returns the keys that could NOT be deleted."""
    from app.images.service import _get_s3_client

    bucket = get_settings().s3_bucket
    failed: set[str] = set()
    for start in range(0, len(keys), 1000):
        chunk = keys[start:start + 1000]
        try:
            answer = _get_s3_client().delete_objects(
                Bucket=bucket, Delete={"Objects": [{"Key": k} for k in chunk], "Quiet": True}
            )
            failed.update(e["Key"] for e in answer.get("Errors", []))
        except Exception:
            logger.exception("Could not delete %d photos from storage", len(chunk))
            failed.update(chunk)
    return failed


async def purge_deleted_jobs(db: AsyncSession, org_id: UUID, now: datetime | None = None) -> dict:
    """Clear this organization's saved copies older than RETENTION_DAYS, oldest first, up to BATCH per run.

    Returns {"jobs": copies removed, "photos": photos removed from storage}. A copy whose photos
    could not all be removed stays, and is tried again on the next run.
    """
    cutoff = (now or datetime.utcnow()) - timedelta(days=RETENTION_DAYS)
    expired = (await db.execute(
        select(DeletedJob)
        .where(DeletedJob.org_id == org_id, DeletedJob.deleted_at < cutoff)
        .order_by(DeletedJob.deleted_at)
        .limit(BATCH)
    )).scalars().all()
    if not expired:
        return {"jobs": 0, "photos": 0}

    keys_by_copy = {copy.id: photo_keys((copy.data or {}).get("submissions")) for copy in expired}
    all_ids = sorted({image_id for keys in keys_by_copy.values() for image_id in keys})
    used = await images_still_used(db, all_ids, [copy.id for copy in expired])

    removable = {image_id: key for keys in keys_by_copy.values() for image_id, key in keys.items() if image_id not in used}
    failed_keys = _remove_from_storage(sorted(set(removable.values()))) if removable else set()
    gone = {image_id: key for image_id, key in removable.items() if key not in failed_keys}

    if gone:
        # The image records go with the files (their annotations follow through the foreign key).
        await db.execute(
            delete(Image).where(Image.id.in_([UUID(i) for i in gone]), Image.s3_key.in_(list(gone.values())))
        )
    done = 0
    for copy in expired:
        if any(key in failed_keys for key in keys_by_copy[copy.id].values()):
            continue  # keep it, so the leftover photos are tried again next time
        await db.delete(copy)
        done += 1
    await db.commit()
    return {"jobs": done, "photos": len(set(gone.values()))}
