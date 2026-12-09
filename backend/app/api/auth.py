from fastapi import APIRouter, Request
from sqlalchemy import select

from app.core.deps import DB, CurrentUser
from app.core.errors import AppError
from app.core.ratelimit import limiter
from app.core.security import create_token, hash_password, verify_password
from app.models import User
from app.schemas import Credentials, Token, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
@limiter.limit("10/minute")
async def register(request: Request, body: Credentials, db: DB):
    email = body.email.lower()
    if await db.scalar(select(User).where(User.email == email)):
        raise AppError(409, "email_taken", "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password))
    db.add(user)
    await db.commit()
    return user


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
async def login(request: Request, body: Credentials, db: DB):
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Wrong email or password")
    return Token(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user
