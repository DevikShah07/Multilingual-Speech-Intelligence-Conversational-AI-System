import asyncio
import os
import subprocess
import sys
from pathlib import Path

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://msi:msi@localhost:5432/msi_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["RATE_LIMIT"] = "10000/minute"
os.environ["MAX_UPLOAD_MB"] = "1"

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import engine  # noqa: E402
from app.core.ratelimit import limiter  # noqa: E402
from app.main import app  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _migrate(tmp_path_factory):
    get_settings().data_dir = tmp_path_factory.mktemp("data")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True,
                   env={**os.environ, "ALEMBIC_DATABASE_URL": TEST_DB})


@pytest.fixture(autouse=True)
async def _clean_db():
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE users, recordings, jobs CASCADE"))
    limiter.reset()
    yield


@pytest.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def make_user(client, email="a@example.com", password="password123") -> dict:
    r = await client.post("/api/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    r = await client.post("/api/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
async def auth(client):
    return await make_user(client)
