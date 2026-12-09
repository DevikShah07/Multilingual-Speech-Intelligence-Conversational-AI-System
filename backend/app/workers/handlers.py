"""Job handlers. Importing this module registers them with the runner."""
from pathlib import Path

from sqlalchemy import update

from app.core.db import SessionLocal
from app.models import Job, Recording, Transcript
from app.services import pipeline
from app.workers.runner import handler


async def _save_stages(job_id, stages):
    async with SessionLocal() as db:
        await db.execute(update(Job).where(Job.id == job_id).values(stages=stages))
        await db.commit()


@handler("process_audio")
async def process_audio(job: Job) -> dict:
    async with SessionLocal() as db:
        rec = await db.get(Recording, job.recording_id)
        if not rec:
            raise RuntimeError("recording was deleted")
        original = Path(rec.original_path)
    cfg = pipeline.ProcessConfig.model_validate(job.params)
    try:
        data, stages = await pipeline.run(original, cfg)
    except pipeline.StageFailed as e:
        await _save_stages(job.id, e.stages)
        raise
    await _save_stages(job.id, stages)

    async with SessionLocal() as db:
        rec = await db.get(Recording, job.recording_id)
        if not rec:  # deleted while processing
            raise RuntimeError("recording was deleted")
        rec.audio_meta = data["audio"]
        tr = await db.get(Transcript, rec.id)
        if tr:
            tr.data, tr.version = data, tr.version + 1
        else:
            db.add(Transcript(recording_id=rec.id, data=data))
        await db.commit()
    return {"recording_id": str(job.recording_id), "segments": len(data["segments"]), "language": data["language"]}
