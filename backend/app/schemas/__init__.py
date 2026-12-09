from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: UUID
    email: EmailStr


class RecordingOut(ORM):
    id: UUID
    filename: str
    size_bytes: int
    consent: bool
    access_scope: str
    audio_meta: dict | None
    created_at: datetime
    retention_until: datetime | None


class JobOut(ORM):
    id: UUID
    type: str
    status: str
    recording_id: UUID | None
    params: dict
    stages: list
    result: dict | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
