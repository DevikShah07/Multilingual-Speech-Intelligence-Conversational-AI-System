from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models import Recording, User

DB = Annotated[AsyncSession, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


async def current_user(db: DB, cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    uid = decode_token(cred.credentials) if cred else None
    user = await db.get(User, uid) if uid else None
    if not user:
        raise AppError(401, "unauthorized", "Missing or invalid token")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def owned_recording(db: AsyncSession, user: User, recording_id: UUID) -> Recording:
    rec = await db.get(Recording, recording_id)
    # 404 (not 403) so other users' recording ids are not revealed
    if not rec or rec.owner_id != user.id:
        raise AppError(404, "not_found", "Recording not found")
    return rec
