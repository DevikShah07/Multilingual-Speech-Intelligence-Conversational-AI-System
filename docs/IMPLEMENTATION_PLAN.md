# Implementation plan

Order follows the spec's roadmap (section 18). Each phase ends with its tests passing before the next starts. Progress is tracked in [PROGRESS.md](PROGRESS.md).

## Module dependencies

```mermaid
flowchart LR
  core[core: config, db, auth, errors, model registry] --> audio
  audio --> vad --> asr --> alignment
  audio --> diarization --> alignment
  alignment --> analytics_acoustic[analytics: acoustic]
  alignment --> llm_analytics[analytics: LLM]
  llm[llm client] --> llm_analytics
  alignment --> rag
  embed[embeddings BGE-M3] --> rag
  rag --> voice[voice chat]
  asr --> voice
  llm --> voice
  tts --> voice
  asr & diarization & rag & voice --> evaluation
```

## Phases

| # | Phase | Delivers | Needs from user | Rough downloads |
|---|---|---|---|---|
| 1 | Foundation | git repo, monorepo layout, FastAPI skeleton (config, errors, auth, rate limit, Swagger), Postgres in Docker + Alembic, job queue + worker, React/Vite/Tailwind/shadcn shell with 7 pages + dark mode, `.env.example`, docker-compose | Install FFmpeg (winget), start Docker Desktop | ~1 GB (Postgres image, npm deps) |
| 2 | Core speech | Validation + FFmpeg/Librosa preprocessing, Silero VAD, faster-whisper (default `small` INT8 on CPU; size, device, precision, beam and batch configurable), transcript storage/export (JSON/TXT/SRT/VTT), Audio Playground + Transcript Studio with waveform and click-to-play | — | PyTorch CPU ~0.3 GB (CUDA build only if needed later), Whisper small ~0.5 GB |
| 3 | Speaker intelligence | pyannote diarization on CPU, word↔speaker alignment with overlap/ambiguity flags, speaker rename, acoustic analytics (durations, turns, WPM, pauses, overlap, interruptions, pitch/energy) | `HF_TOKEN` + accept pyannote model terms | ~0.1 GB |
| 4 | LLM intelligence | vLLM container with Gemma 3 4B IT W4A16 on GPU (VRAM load test first), LLM client, Pydantic schemas, summaries/topics/entities/intent/actions/decisions/sentiment with segment citations, Speech Analytics page | `HF_TOKEN` + accept Gemma terms | vLLM image ~10 GB, Gemma 3 4B 4-bit ~3 GB |
| 5 | Speech-to-RAG | chunking, BGE-M3 dense+sparse on CPU, Pinecone hybrid index, hybrid search, rerank, citation answers, doc ingestion (PDF/TXT/DOCX), RAG Playground with full observability | `PINECONE_API_KEY` (required) | BGE-M3 ~2.3 GB, reranker ~1.1 GB |
| 6 | Voice AI | `/ws/transcribe`, `/ws/voice-chat`, end-of-turn, partials, memory, language adaptation, streaming LLM, sentence-level Sarvam TTS, barge-in/cancel, echo prevention, Voice Assistant page | `SARVAM_API_KEY` | — |
| 7 | Evaluation & optimisation | dataset loaders (FLEURS, Common Voice, AMI subsets), normalisation rules, WER/CER/DER/VAD F1/RTF/latency/GPU mem/Recall@K/MRR/faithfulness, MLflow tracking, Model Evaluation page + reports, optional IndicConformer adapter | Accept dataset licences (some gated) | 2–10 GB datasets (subset sizes chosen with you) |
| 8 | Production readiness | security hardening, retention job, deletion cascade incl. vectors, monitoring, full test suite, README + API docs + diagrams, compose for Linux GPU hosts | — | — |

## Risks to resolve early

1. **4 GB VRAM**: GPU is reserved for Gemma (agreed architecture). If Gemma 3 4B W4A16 does not fit after the desktop's ~0.5 GB, options are a shorter context window, or a remote GPU (same code, different `LLM_BASE_URL`). Decided by measurement in Phase 4.
2. **CPU speed**: Whisper small INT8 and pyannote on a 6-core CPU; real-time factor measured in Phase 2/3 and reported as is.
3. **vLLM on Windows**: only via Docker/WSL2. Docker Desktop must have WSL2 GPU support working; checked with a CUDA container at the start of Phase 4.
4. **Gujarati ASR quality** with Whisper small is expected to be weak; the IndicConformer comparison in Phase 7 measures this rather than assuming.
5. **Dataset licences**: Common Voice and some AI4Bharat sets need acceptance; FLEURS (CC-BY-4.0) is the default benchmark source.

## Testing strategy

- Unit tests with mocked models and external services (pytest, httpx test client). Synthetic audio fixtures generated in code (silence, tones, noise, clipped, corrupted bytes).
- Integration tests marked `@pytest.mark.real_model`, skipped automatically when the model or GPU is absent.
- Frontend: Vitest for logic, Playwright for a smoke E2E across the 7 pages.
- All reported metrics come from scripts in `evaluation/` that write results to MLflow and `evaluation/results/`. No hand-entered numbers.
