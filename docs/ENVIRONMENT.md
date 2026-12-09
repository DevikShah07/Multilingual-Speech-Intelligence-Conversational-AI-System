# Environment audit (2026-12-09)

Measured on the development machine with `nvidia-smi`, `Get-CimInstance`, `py -0p`, `docker`, `wsl -l -v`.

| Item | Found | Impact |
|---|---|---|
| GPU | NVIDIA RTX 3050 Laptop, **4 GB VRAM** (~0.5 GB already used by desktop apps), Ampere, compute capability 8.6 | Biggest constraint. One mid-size model on GPU at a time. |
| Driver / CUDA | Driver 581.42, CUDA runtime 13.0 | PyTorch CUDA 12.x wheels work with this driver. `nvcc` not installed (not needed for wheels). |
| CPU | Intel i5-11400H, 6 cores / 12 threads | CPU INT8 Whisper is usable for small/base models. |
| RAM | 15.7 GB | vLLM + Whisper + pyannote + Postgres together is tight. |
| Disk | C: 52 GB free, D: 56 GB free | Enough for models (~10–15 GB) if cached on D:. |
| Python | 3.15.2 (default), **3.12.6**, 3.11.9 | Use **3.12** for the backend. 3.15 is too new for PyTorch/ctranslate2 wheels. |
| uv | 0.7.15 | Use uv for the Python env. |
| Node / npm | 24.22.1 / 11.6.4 | Fine for Vite + React + TS. |
| FFmpeg | installed 9.1 (winget, 2026-12-09); was missing at audit | Required (preprocessing, video extraction, pyannote/torchcodec). Install via `winget install Gyan.FFmpeg`. |
| Docker | Docker Desktop installed, **engine not running** | Needed for Postgres and for vLLM (Linux-only). |
| WSL | Only `docker-desktop` distro, stopped | vLLM must run in a Linux container through WSL2. |
| PostgreSQL | not installed natively | Run in Docker. |
| Git | installed; folder is **not** a git repo yet | `git init` in Phase 1. |

## Compatibility findings

- **vLLM** officially supports Linux only; on Windows it runs under WSL2/Docker. GPU compute capability 8.6 meets Docker Model Runner's >= 8.0 requirement.
- **Gemma**: current family is Gemma 4 (E2B, E4B, 12B, 26B A4B, 31B). Gemma 4 E4B W4A16 is reported at ~9.8 GB loaded in vLLM, so it does not fit 4 GB. Per the agreed architecture (Gemma 4B, 4-bit, GPU) the default is **Gemma 3 4B IT W4A16** (~2.6 GB weights). Fit to be verified by a load test in Phase 4.
- **faster-whisper** (CTranslate2): agreed setup is `small` INT8 on CPU. Other sizes and GPU stay configurable for comparison.
- **pyannote.audio 4 + `speaker-diarization-community-1`**: CC-BY-4.0, gated on Hugging Face. Needs the user to accept the model conditions and provide an `HF_TOKEN`.
- **Silero VAD**: MIT, tiny, CPU is enough.
- **BGE-M3**: MIT, ~2.3 GB fp32 / ~1.1 GB fp16; gives dense + sparse vectors in one model (good for hybrid search).
- **Pinecone**: cloud service, needs `PINECONE_API_KEY`. Supports hybrid (dense + sparse) indexes.
- **Sarvam AI TTS (Bulbul v3 / v4 Flash)**: supports hi-IN, gu-IN, en-IN. 2500 chars per REST request. Needs `SARVAM_API_KEY`.
- **Indic ASR adapter** (AI4Bharat IndicConformer): optional, heavy (NeMo). Planned last in Phase 7.

## Credentials needed from the user (none used until provided)

`HF_TOKEN` (pyannote + Gemma downloads), `PINECONE_API_KEY` (required, Pinecone is the vector DB), `SARVAM_API_KEY`.
