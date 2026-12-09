from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.middleware import SlowAPIMiddleware

from app.api import auth, health, jobs, processing, recordings
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.ratelimit import limiter

# Windows: psycopg async needs a selector loop, so run uvicorn with --loop asyncio:SelectorEventLoop


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Multilingual Speech Intelligence API",
        version="0.1.0",
        description="Speech processing, analytics, RAG and voice assistant API. Authenticate with "
                    "`POST /api/auth/login` and send `Authorization: Bearer <token>`.",
    )
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins.split(","), allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def body_size_limit(request: Request, call_next):
        # reject oversize uploads before the multipart body is spooled to disk
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > (s.max_upload_mb + 1) * (1 << 20):
            return JSONResponse({"error": {"code": "file_too_large",
                                           "message": f"Request exceeds {s.max_upload_mb} MB",
                                           "details": None}}, status_code=413)
        return await call_next(request)

    register_error_handlers(app)
    for r in (health.router, auth.router, recordings.router, processing.router, jobs.router):
        app.include_router(r)
    return app


app = create_app()
