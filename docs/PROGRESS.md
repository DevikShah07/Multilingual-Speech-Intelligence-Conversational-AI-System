# Progress checklist

Legend: [x] done and tested, [ ] not started, [~] in progress.

## Phase 0: Planning
- [x] Inspect folder and hardware ([ENVIRONMENT.md](ENVIRONMENT.md))
- [x] Verify library/model compatibility
- [x] Architecture ([ARCHITECTURE.md](ARCHITECTURE.md)) and plan ([IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md))
- [x] Plan approved by user (hybrid local + cloud architecture, 2026-12-09)

## Phase 1: Foundation
- [x] git init, monorepo layout, .gitignore, .env.example
- [~] FFmpeg installed (winget install in progress), Docker Desktop running
- [x] Python 3.12 env (uv), FastAPI app, config, errors, Swagger
- [x] Auth (JWT, argon2), rate limiting (slowapi), upload size/type limits, consent flag
- [x] Postgres (Docker) + Alembic migrations (users, recordings, jobs)
- [x] Job queue (Postgres SKIP LOCKED) + worker process
- [x] Frontend shell: 7 routes, light/dark, API client, login, upload/list/delete
- [x] Tests pass: backend 11 (pytest), frontend 3 (vitest), build OK, checked in browser

## Phase 2: Core speech processing
- [ ] Validation + preprocessing (FFmpeg, Librosa)
- [ ] Silero VAD
- [ ] faster-whisper ASR
- [ ] Transcript storage, edit, export
- [ ] Audio Playground + Transcript Studio
- [ ] Tests pass

## Phase 3: Speaker intelligence
- [ ] pyannote diarization
- [ ] Alignment with overlap/ambiguity handling
- [ ] Acoustic analytics
- [ ] Tests pass

## Phase 4: LLM intelligence
- [ ] vLLM + Gemma VRAM load test (measured)
- [ ] LLM client + Pydantic schemas
- [ ] Structured analytics with citations
- [ ] Speech Analytics page
- [ ] Tests pass

## Phase 5: Speech-to-RAG
- [ ] Chunking + BGE-M3 dense/sparse
- [ ] Pinecone + local dev store
- [ ] Hybrid retrieval, rerank, grounded answers
- [ ] Document ingestion
- [ ] RAG Playground
- [ ] Tests pass

## Phase 6: Conversational voice AI
- [ ] WebSocket transcription + voice chat
- [ ] Memory, language adaptation, streaming
- [ ] Sarvam TTS, interruption, echo prevention
- [ ] Voice Assistant + Pipeline Inspector pages
- [ ] Tests pass

## Phase 7: Evaluation & optimisation
- [ ] Dataset subsets + normalisation rules
- [ ] Metrics + MLflow
- [ ] Benchmarks run, results recorded
- [ ] Model Evaluation page
- [ ] Tests pass

## Phase 8: Production readiness
- [ ] Security, retention, deletion cascade
- [ ] Monitoring, docs, compose
- [ ] Full test suite green
