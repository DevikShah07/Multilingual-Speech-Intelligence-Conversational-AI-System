from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from app.core.deps import DB, CurrentUser, owned_recording
from app.core.errors import AppError
from app.models import Transcript
from app.schemas import JobOut
from app.services.pipeline import ProcessConfig
from app.services.transcripts.export import export
from app.workers import queue

router = APIRouter(tags=["processing"])


class ProcessRequest(ProcessConfig):
    recording_id: UUID


@router.post("/api/audio/process", response_model=JobOut, status_code=202)
async def process(body: ProcessRequest, user: CurrentUser, db: DB):
    """Queue Pipeline A for a recording. Poll `GET /api/jobs/{id}` for status and per-stage details."""
    await owned_recording(db, user, body.recording_id)
    if body.diarization:
        raise AppError(400, "not_available", "Speaker diarization is added in Phase 3")
    params = body.model_dump(mode="json", exclude={"recording_id"})
    return await queue.enqueue(db, owner_id=user.id, type="process_audio", params=params,
                               recording_id=body.recording_id)


@router.get("/api/recordings/{recording_id}/audio")
async def audio_file(recording_id: UUID, user: CurrentUser, db: DB,
                     kind: Literal["original", "processed"] = "original"):
    rec = await owned_recording(db, user, recording_id)
    path = Path(rec.original_path)
    if kind == "processed":
        path = path.with_name("processed_16k.wav")
    if not path.exists():
        raise AppError(404, "not_found", f"No {kind} audio yet")
    return FileResponse(path)


async def _transcript(db, user, recording_id: UUID) -> Transcript:
    await owned_recording(db, user, recording_id)
    tr = await db.get(Transcript, recording_id)
    if not tr:
        raise AppError(404, "not_found", "No transcript yet. Process the recording first.")
    return tr


class TranscriptOut(BaseModel):
    recording_id: UUID
    version: int
    data: dict


@router.get("/api/transcripts/{recording_id}", response_model=TranscriptOut)
async def get_transcript(recording_id: UUID, user: CurrentUser, db: DB):
    tr = await _transcript(db, user, recording_id)
    return TranscriptOut(recording_id=tr.recording_id, version=tr.version, data=tr.data)


class SegmentEdit(BaseModel):
    id: int
    text: str = Field(max_length=5000)


class TranscriptPatch(BaseModel):
    version: int = Field(description="Version being edited; rejected if the transcript changed since")
    segments: list[SegmentEdit] = []
    speaker_names: dict[str, str] = {}


@router.patch("/api/transcripts/{recording_id}", response_model=TranscriptOut)
async def edit_transcript(recording_id: UUID, body: TranscriptPatch, user: CurrentUser, db: DB):
    tr = await _transcript(db, user, recording_id)
    if body.version != tr.version:
        raise AppError(409, "version_conflict", "Transcript changed since you loaded it", {"current": tr.version})
    data = {**tr.data, "segments": [dict(s) for s in tr.data["segments"]]}
    by_id = {s["id"]: s for s in data["segments"]}
    for e in body.segments:
        if e.id not in by_id:
            raise AppError(422, "unknown_segment", f"Segment {e.id} does not exist")
        seg = by_id[e.id]
        if seg["text"] != e.text:
            seg.setdefault("original_text", seg["text"])
            seg["text"], seg["edited"] = e.text, True
            seg["words"] = []  # word timings no longer match the edited text
    data["speaker_names"] = {**data.get("speaker_names", {}), **body.speaker_names}
    tr.data, tr.version = data, tr.version + 1
    await db.commit()
    return TranscriptOut(recording_id=tr.recording_id, version=tr.version, data=tr.data)


@router.get("/api/transcripts/{recording_id}/export")
async def export_transcript(recording_id: UUID, user: CurrentUser, db: DB,
                            format: Literal["json", "txt", "srt", "vtt"] = "json"):
    tr = await _transcript(db, user, recording_id)
    body, media = export(tr.data, format)
    return Response(body, media_type=f"{media}; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="transcript-{recording_id}.{format}"'})
