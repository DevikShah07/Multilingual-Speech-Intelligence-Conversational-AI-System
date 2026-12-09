from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.core.deps import DB

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health(db: DB):
    await db.execute(text("select 1"))
    s = get_settings()
    # which optional integrations are configured (booleans only, never the secrets)
    return {
        "status": "ok",
        "database": "ok",
        "integrations": {
            "huggingface": bool(s.hf_token),
            "pinecone": bool(s.pinecone_api_key),
            "sarvam": bool(s.sarvam_api_key),
        },
    }
