# Multilingual Speech Intelligence & Conversational AI System

Speech processing, analytics, RAG and a voice assistant for English, Hindi, Gujarati and Hinglish.

Status: **Phases 1–2 done** (foundation; preprocessing, VAD, ASR, transcripts). See [docs/PROGRESS.md](docs/PROGRESS.md). Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), plan: [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md), machine audit: [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md).

## Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node 20+
- Docker Desktop (Postgres now, vLLM from Phase 4)
- FFmpeg on PATH (`winget install Gyan.FFmpeg`)

## Run locally (Windows dev machine)

```powershell
copy .env.example .env        # then set JWT_SECRET (and API keys when a phase needs them)
docker compose up -d postgres
```

```powershell
cd backend; uv sync; uv run alembic upgrade head
uv run uvicorn app.main:app --port 8080 --loop asyncio:SelectorEventLoop
```

```powershell
cd backend; uv run python -m app.workers
```

```powershell
cd frontend; npm install; npm run dev
```

Open http://localhost:5173 and create an account. API docs (Swagger): http://localhost:8080/docs.

Notes:
- `--loop asyncio:SelectorEventLoop` is needed on Windows because async psycopg cannot use the default Proactor loop.
- The npm scripts call `node node_modules/...` directly because npm's `.cmd` shims break when the project path contains `&`.

## Tests

```powershell
cd backend; uv run pytest -q
```

```powershell
cd frontend; npm test
```

Backend tests use the `msi_test` database created by `docker/postgres-init.sql`.

## Full stack in Docker (Linux GPU hosts)

```bash
docker compose --profile full up -d --build
```

## API (so far)

| Method | Path | Purpose |
|---|---|---|
| POST | /api/auth/register, /api/auth/login | Account and JWT |
| GET | /api/auth/me | Current user |
| POST | /api/audio/upload | Upload audio/video (consent required, size and type checked) |
| GET | /api/recordings, /api/recordings/{id} | Own recordings only |
| DELETE | /api/recordings/{id} | Delete recording, files and jobs |
| GET | /api/jobs/{id} | Job status |
| GET | /api/health | DB status and which integrations are configured |

Every error uses `{"error": {"code", "message", "details"}}`.
