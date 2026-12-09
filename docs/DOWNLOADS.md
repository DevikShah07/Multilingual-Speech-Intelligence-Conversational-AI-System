# Manual downloads

Run these in PowerShell. Every model goes into the default Hugging Face cache
(`C:\Users\devik\.cache\huggingface\hub`), which is where the backend looks, so nothing needs to be copied.
`hf download` resumes after a dropped connection: if it fails, run the same command again.

## 1. Python packages (Phase 2)

An install may already be running from Claude. Check it first:

```powershell
Get-Content "C:\Users\devik\AppData\Local\Temp\claude\s\061437582690\scratchpad\uv-sync.log" -Tail 5 -Wait
```

Check what is installed so far:

```powershell
cd "D:\Projects\Multilingual Speech Intelligence & Conversational AI System\backend"; uv pip list | Select-String "torch|faster-whisper|silero|librosa|jiwer"
```

If no install is running (no `uv` process in Task Manager) and packages are missing:

```powershell
cd "D:\Projects\Multilingual Speech Intelligence & Conversational AI System\backend"; $env:UV_HTTP_TIMEOUT="3600"; uv sync
```

Don't run two `uv sync` at once. Silero VAD's model ships inside the `silero-vad` package, so it needs no separate download.

## 2. Models

`uvx` runs the Hugging Face CLI on its own, so this is safe while the package install is running.

| Phase | Model | Size | Command |
|---|---|---|---|
| 2 | Whisper small (CTranslate2) | ~0.5 GB | `uvx --from huggingface_hub hf download Systran/faster-whisper-small` |
| 3 | pyannote diarization | ~0.03 GB | `uvx --from huggingface_hub hf download pyannote/speaker-diarization-community-1 --token $env:HF_TOKEN` |
| 4 | Gemma 3 4B IT, 4-bit (vLLM) | ~3 GB | `uvx --from huggingface_hub hf download RedHatAI/gemma-3-4b-it-quantized.w4a16 --token $env:HF_TOKEN` |
| 5 | BGE-M3 embeddings | ~4.3 GB | already in your cache, nothing to do |
| 5 | bge-reranker-v2-m3 | ~2.2 GB | `uvx --from huggingface_hub hf download BAAI/bge-reranker-v2-m3` |

Before the pyannote and Gemma downloads:
1. Accept the terms on https://huggingface.co/pyannote/speaker-diarization-community-1 and https://huggingface.co/google/gemma-3-4b-it.
2. Create a read token at https://huggingface.co/settings/tokens.
3. Put `HF_TOKEN=hf_...` in the project's `.env` file. For the commands above, also set it in the shell with `$env:HF_TOKEN="hf_..."`.

Optional, for comparing Whisper sizes in Phase 7: `Systran/faster-whisper-medium` (~1.5 GB), `Systran/faster-whisper-large-v3` (~3 GB).

Check which models are downloaded:

```powershell
Get-ChildItem "$HOME\.cache\huggingface\hub" -Directory | Select-Object Name
```

## 3. Docker image (Phase 4)

```powershell
docker pull vllm/vllm-openai:latest
```

About 10 GB. `docker pull` also resumes layers after a failure. Check it with `docker images vllm/vllm-openai`.
The image tag will be pinned once the Gemma load test passes on this GPU.

## 4. Datasets (Phase 7)

Chosen with you at Phase 7 (subset sizes depend on download speed). Not needed yet.
