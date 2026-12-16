from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from mangum import Mangum

from app.annotations.router import router as annotations_router
from app.images.router import router as images_router
from app.jobs.router import router as jobs_router
from app.workflows.router import router as workflows_router
from app.groups.router import router as groups_router
from app.sites.router import router as sites_router, group_sites_router
from app.invitations.router import invite_router, invitations_router
from app.users.router import auth_router, org_router, users_router
from app.db import get_db
from fastapi import Depends

app = FastAPI(title="Vizbot API", version="0.1.0")

# Lambda can return at most 6 MB. A worker with thousands of jobs gets a bigger list
# than that, so responses are gzipped (apps and browsers unpack them by themselves).
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workflows_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(groups_router, prefix="/api/v1")
app.include_router(sites_router, prefix="/api/v1")
app.include_router(group_sites_router, prefix="/api/v1")
app.include_router(images_router, prefix="/api/v1")
app.include_router(annotations_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(org_router, prefix="/api/v1")
app.include_router(invite_router, prefix="/api/v1")
app.include_router(invitations_router, prefix="/api/v1")


@app.get("/test/workflows")
async def test_create_workflow(db=Depends(get_db)):
    """Temporary test route — remove later"""
    from app.workflows.models import Workflow
    from uuid import uuid4
    wf = Workflow(
        org_id=uuid4(),
        name="Test Workflow",
        description="Testing DB connection",
        created_by="test-user",
    )
    db.add(wf)
    await db.commit()
    await db.refresh(wf)
    return {"id": str(wf.id), "name": wf.name}


@app.get("/health")
async def health():
    return {"status": "ok"}


# Lambda handler
handler = Mangum(app, lifespan="off")
