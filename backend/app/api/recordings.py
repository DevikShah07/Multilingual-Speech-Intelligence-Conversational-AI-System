import shutil
import uuid
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Form, UploadFile
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser, owned_recording
from app.core.errors import AppError
from app.models import Recording
from app.models.base import utcnow
from app.schemas import RecordingOut

router = APIRouter(tags=["recordings"])
_CHUNK = 1 << 20


@router.post("/api/audio/upload", response_model=RecordingOut, status_code=201)
async def upload_audio(user: CurrentUser, db: DB, file: UploadFile, consent: bool = Form(...)):
    """Store an audio/video file for later processing. Decoding checks run in the processing job."""
    s = get_settings()
    if not consent:
        raise AppError(400, "consent_required", "Confirm that all speakers consented to processing")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in s.allowed_audio_ext + s.allowed_video_ext:
        raise AppError(415, "unsupported_format", f"Unsupported file type '{ext or 'none'}'",
                       {"allowed": list(s.allowed_audio_ext + s.allowed_video_ext)})

    rid = uuid.uuid4()
    folder = s.recordings_dir / str(rid)
    folder.mkdir(parents=True)
    dest = folder / f"original{ext}"
    limit, size = s.max_upload_mb * _CHUNK, 0
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(_CHUNK):
                size += len(chunk)
                if size > limit:
                    raise AppError(413, "file_too_large", f"File exceeds {s.max_upload_mb} MB")
                out.write(chunk)
        if size == 0:
            raise AppError(400, "empty_file", "Uploaded file is empty")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise

    rec = Recording(
        id=rid, owner_id=user.id, filename=Path(file.filename).name[:255], original_path=str(dest),
        size_bytes=size, consent=True,
        retention_until=utcnow() + timedelta(days=s.retention_days) if s.retention_days else None,
    )
    db.add(rec)
    await db.commit()
    return rec


@router.get("/api/recordings", response_model=list[RecordingOut])
async def list_recordings(user: CurrentUser, db: DB):
    rows = await db.scalars(
        select(Recording).where(Recording.owner_id == user.id).order_by(Recording.created_at.desc())
    )
    return rows.all()


@router.get("/api/recordings/{recording_id}", response_model=RecordingOut)
async def get_recording(recording_id: UUID, user: CurrentUser, db: DB):
    return await owned_recording(db, user, recording_id)


@router.delete("/api/recordings/{recording_id}", status_code=204)
async def delete_recording(recording_id: UUID, user: CurrentUser, db: DB):
    """Deletes the recording, its files and (via FK cascade) its jobs. Vector records are removed from Phase 5 on."""
    rec = await owned_recording(db, user, recording_id)
    await db.delete(rec)
    await db.commit()
    shutil.rmtree(Path(rec.original_path).parent, ignore_errors=True)
