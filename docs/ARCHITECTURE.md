# Architecture

## Agreed hybrid architecture (set by the user, 2026-12-09)

| Component | Model / technology | Runs on |
|---|---|---|
| ASR | faster-whisper `small`, INT8 | CPU |
| Speaker diarization | pyannote.audio (`speaker-diarization-community-1`) | CPU |
| LLM | Gemma 4B class, 4-bit, served by vLLM | GPU (the only model on the GPU) |
| Embeddings | BGE-M3 (default, gives dense + sparse for hybrid search); E5-small as a lighter dense-only option | CPU |
| Reranker | bge-reranker-v2-m3 | CPU |
| VAD | Silero VAD | CPU |
| TTS | Sarvam AI | External API |
| Vector DB | Pinecone | Cloud |

**Which Gemma 4B:** Gemma 4 E4B needs about 9.8 GB of VRAM in vLLM even at W4A16 (embeddings stay BF16), so it cannot fit a 4 GB card. The default is therefore **Gemma 3 4B IT, W4A16** (`RedHatAI/gemma-3-4b-it-quantized.w4a16`, ~2.6 GB weights), text-only, short `max_model_len`, `--enforce-eager`. It is configurable through `LLM_MODEL`. Whether it fits next to the desktop's ~0.5 GB is decided by a measured load test in Phase 4. If it does not fit, the fallback is a remote vLLM server through `LLM_BASE_URL` (no code change).

Because the GPU holds only the LLM, there is no model swapping on the GPU. CPU models are loaded once and reused.

## Deployment view (this machine: RTX 3050 4 GB, 16 GB RAM)

```mermaid
flowchart LR
  subgraph Browser
    UI[React + TS + Tailwind + shadcn/ui dashboard]
  end
  subgraph Windows host
    API[FastAPI app<br/>REST + WebSockets]
    W[Worker process<br/>job queue]
    MR[Model registry<br/>lazy load, reuse, GPU budget]
  end
  subgraph Docker / WSL2
    PG[(PostgreSQL)]
    VLLM[vLLM OpenAI-compatible server<br/>Gemma 3 4B IT w4a16]
  end
  subgraph External
    PC[(Pinecone)]
    SV[Sarvam AI TTS]
    HF[Hugging Face model hub]
  end
  UI <-->|HTTP / WS| API
  API --> PG
  API -->|enqueue| W
  W --> MR
  MR -->|faster-whisper small INT8, Silero, pyannote, BGE-M3, reranker| CPU[(CPU)]
  VLLM --> GPU[(GPU 4 GB)]
  W --> VLLM
  API --> VLLM
  W --> PC
  API --> PC
  API --> SV
  MR -.download once.-> HF
```

Why the backend runs natively on Windows (not in Docker): GPU passthrough for faster-whisper/pyannote is simpler and debuggable natively, and the dashboard needs fast iteration. A full `docker-compose.yml` (backend + worker + postgres + vllm) is still delivered for Linux/production hosts.

## Pipelines

```mermaid
flowchart TB
  subgraph A[Pipeline A: Speech Processing]
    a1[Upload / mic / WS stream] --> a2[Validate] --> a3[FFmpeg decode → 16 kHz mono PCM<br/>Librosa stats, clipping, normalisation]
    a3 --> a4[Silero VAD] --> a5[Language ID<br/>whisper detect] --> a6[faster-whisper ASR<br/>word timestamps]
    a3 --> a7[pyannote diarization]
    a6 --> a8[Timestamp alignment<br/>word ↔ speaker, overlap flags]
    a7 --> a8 --> a9[Structured transcript JSON]
  end
  subgraph B[Pipeline B: Speech Intelligence]
    a9 --> b1[Speaker-aware chunking] --> b2[BGE-M3 dense + sparse] --> b3[(Pinecone)]
    a9 --> b4[Gemma structured analysis<br/>Pydantic-validated, segment citations]
    a3 --> b5[Acoustic analytics<br/>pitch, energy, pauses, overlap]
  end
  subgraph C[Pipeline C: Voice AI]
    c1[Mic over WS] --> c2[VAD + end-of-turn] --> c3[ASR] --> c4[History + query refine]
    c4 --> c5[Hybrid retrieval] --> c6[Cross-encoder rerank] --> c7[Gemma streaming answer] --> c8[Sarvam TTS per sentence] --> c9[Playback]
  end
  b3 --> c5
```

## Key design decisions and trade-offs

| Decision | Choice | Trade-off |
|---|---|---|
| GPU budget (4 GB) | GPU is reserved for Gemma in vLLM. All speech and embedding models run on CPU, loaded once by a `ModelRegistry` and reused. `ASR_DEVICE` etc. stay configurable for bigger GPUs. | CPU Whisper small and CPU pyannote are slower than GPU (RTF measured in Phase 7), and Whisper small is less accurate than large-v3, especially for Gujarati. |
| LLM serving | vLLM in Docker (WSL2), accessed through its OpenAI-compatible API. The LLM client only needs a base URL, so a remote GPU server can be used without code changes. | If Gemma 4 E2B does not fit next to the desktop's VRAM use, it must run on a remote GPU. Verified by a load test, not assumed. |
| Job queue | Postgres-backed queue (`SELECT … FOR UPDATE SKIP LOCKED`) with a separate worker process. | No Redis/Celery to install. Lower throughput than Celery, fine for a single-GPU box. |
| Streaming ASR | Chunk-based near-real-time: VAD-gated rolling buffer, re-decode the tail for partials, finalise on end-of-turn. | This is **not** native streaming ASR; it is labelled as such in UI and docs. |
| Hybrid retrieval | BGE-M3 dense + BGE-M3 sparse (lexical weights) in one Pinecone hybrid index; alpha weighting in the query. | One model for both vectors saves VRAM; sparse is learned, not BM25. |
| Reranker | `BAAI/bge-reranker-v2-m3` (multilingual cross-encoder). | ~570M params; runs on CPU if GPU is busy (slower). |
| Development adapters | Pinecone is the real vector store. A `LocalVectorStore` (numpy, same interface) exists only for automated tests and offline dev, and is labelled. TTS without a key returns a clear "not configured" error. LLM has no fake adapter: analytics endpoints report the LLM as unavailable. | Clearly marked in API responses (`adapter: "dev-local"`). No fabricated outputs. |
| Sentiment | Transcript-based, from the LLM, per segment with citations. Acoustic features shown separately as measurements only. | No emotion inference from voice, by design. |
| Auth | JWT (bearer) with users table; every recording, chunk and vector carries `owner_id` + `access_scope`; retrieval always filters by it. | Single-tenant deployments still pay the small cost. |
| Prompt injection | Retrieved text is wrapped in delimited "untrusted context" blocks, system prompt forbids following instructions inside it; tests cover it. | Mitigation, not a guarantee; documented. |

## Data model (PostgreSQL)

`users`, `recordings` (owner, file paths, audio metadata, consent flag, retention_until), `jobs` (type, status, stage timings, errors), `transcripts` (versioned JSON), `speakers` (label ↔ display name per recording), `analytics`, `knowledge_documents`, `chunks` (mirror of vector metadata for deletion and audits), `pipeline_traces` (per-stage input/output summaries for the Inspector), `evaluation_runs`.

## What leaves the machine

| Data | Destination | When |
|---|---|---|
| Transcript chunks, knowledge-doc chunks, embeddings + metadata | Pinecone (cloud) | On indexing. Required for RAG. |
| Text of assistant replies | Sarvam AI | Only when TTS is requested. |
| Nothing (model downloads only) | Hugging Face | First run. |

Raw audio never leaves the machine.
