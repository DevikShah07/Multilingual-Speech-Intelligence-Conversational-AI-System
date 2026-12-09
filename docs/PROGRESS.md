# Progress checklist

Legend: [x] done and tested, [ ] not started, [~] in progress.

## Phase 0: Planning
- [x] Inspect folder and hardware ([ENVIRONMENT.md](ENVIRONMENT.md))
- [x] Verify library/model compatibility
- [x] Architecture ([ARCHITECTURE.md](ARCHITECTURE.md)) and plan ([IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md))
- [x] Plan approved by user (hybrid local + cloud architecture, 2026-12-09)

## Phase 1: Foundation
- [x] git init, monorepo layout, .gitignore, .env.example
- [x] FFmpeg 9.1 installed (winget, user scope), Docker Desktop running
- [x] Python 3.12 env (uv), FastAPI app, config, errors, Swagger
- [x] Auth (JWT, argon2), rate limiting (slowapi), upload size/type limits, consent flag
- [x] Postgres (Docker) + Alembic migrations (users, recordings, jobs)
- [x] Job queue (Postgres SKIP LOCKED) + worker process
- [x] Frontend shell: 7 routes, light/dark, API client, login, upload/list/delete
- [x] Tests pass: backend 11 (pytest), frontend 3 (vitest), build OK, checked in browser

## Phase 2: Core speech processing
- [x] Validation + preprocessing (ffprobe/FFmpeg to 16 kHz mono PCM, optional loudnorm and afftdn, clipping/level checks)
- [x] Silero VAD (threshold, padding, min speech/silence configurable); ASR runs only on speech via `clip_timestamps`, timestamps stay on the original timeline
- [x] faster-whisper ASR: model size, CPU/GPU, INT8/FP16/FP32, beam, batched inference, auto/manual language, per-segment language re-detection, word timestamps, raw logprob / no-speech stats
- [x] Transcript storage (versioned), edit with conflict check, export JSON/TXT/SRT/VTT
- [x] Audio Playground (upload, mic recording, settings, stage-by-stage job status, original/processed waveforms with VAD regions) + Transcript Studio (click-to-play, word timestamps, search, edit, export)
- [x] Tests: 29 automated (mocked ASR) + 1 real-model test
- Deferred by plan: streaming partial transcripts and end-of-turn detection (Phase 6), Indic ASR adapter and Hindi/Gujarati accuracy (Phase 7)

Measured on this machine (2026-12-09), Whisper small INT8 on CPU, one synthetic English sentence (Windows SAPI voice):
WER 0.000, language `en` p=0.997. A 9.2 s clip took 5.9 s of ASR with batch size 4 (RTF 0.64, model already loaded).
These are smoke checks, not benchmarks; Phase 7 measures real datasets.

## Phase 3: Speaker intelligence
- [x] pyannote.audio 4.2 diarization on CPU (`speaker-diarization-community-1`), auto or fixed speaker count, min/max range; refuses clearly without HF_TOKEN
- [x] Alignment: words assigned by timestamp overlap, segments split at speaker changes, `overlap` / `ambiguous` / unknown-speaker flags instead of guessed labels, stable SPEAKER_1..N labels
- [x] Acoustic analytics: talk time/share, talk-to-listen, turns, words, WPM, silence, pauses, overlap regions, possible interruptions, YIN f0 and RMS energy per speaker
- [x] Speaker rename (validated), `GET /api/analytics/{id}`, speaker colours in Transcript Studio, Speech Analytics page (acoustic part, click-to-play timeline)
- [x] Tests: 37 automated (mocked diarization)
- [ ] Real pyannote run: blocked until the HF account accepts the model's gated-access terms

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
