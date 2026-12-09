"""Postgres-backed job queue. Workers claim jobs with FOR UPDATE SKIP LOCKED, so several workers never take the same job."""
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job
from app.models.base import utcnow


async def enqueue(db: AsyncSession, *, owner_id: UUID, type: str, params: dict | None = None,
                  recording_id: UUID | None = None) -> Job:
    job = Job(owner_id=owner_id, type=type, params=params or {}, recording_id=recording_id, stages=[])
    db.add(job)
    await db.commit()
    return job


async def claim(db: AsyncSession, types: list[str]) -> Job | None:
    """Atomically move the oldest queued job of a handled type to running."""
    job = await db.scalar(
        select(Job).where(Job.status == "queued", Job.type.in_(types))
        .order_by(Job.created_at).limit(1).with_for_update(skip_locked=True)
    )
    if job:
        job.status, job.started_at, job.attempts = "running", utcnow(), job.attempts + 1
        await db.commit()
    return job


async def finish(db: AsyncSession, job_id: UUID, *, result: dict | None = None, error: str | None = None,
                 stages: list | None = None) -> None:
    values = {"status": "failed" if error else "succeeded", "result": result, "error": error,
              "finished_at": utcnow()}
    if stages is not None:
        values["stages"] = stages
    # don't overwrite a job the user cancelled while it ran
    await db.execute(update(Job).where(Job.id == job_id, Job.status == "running").values(**values))
    await db.commit()


async def requeue_stale(db: AsyncSession) -> int:
    """On worker start: jobs left 'running' by a crashed worker go back to the queue."""
    res = await db.execute(update(Job).where(Job.status == "running").values(status="queued", started_at=None))
    await db.commit()
    return res.rowcount
