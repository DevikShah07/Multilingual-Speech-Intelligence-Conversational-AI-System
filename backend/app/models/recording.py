import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class Recording(IdMixin, Base):
    __tablename__ = "recordings"
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    original_path: Mapped[str] = mapped_column(String(1024))
    size_bytes: Mapped[int]
    consent: Mapped[bool]
    access_scope: Mapped[str] = mapped_column(String(64), default="private")
    audio_meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
