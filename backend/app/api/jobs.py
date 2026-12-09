from uuid import UUID

from fastapi import APIRouter

from app.core.deps import DB, CurrentUser
from app.core.errors import AppError
from app.models import Job
from app.schemas import JobOut

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: UUID, user: CurrentUser, db: DB):
    job = await db.get(Job, job_id)
    if not job or job.owner_id != user.id:
        raise AppError(404, "not_found", "Job not found")
    return job
