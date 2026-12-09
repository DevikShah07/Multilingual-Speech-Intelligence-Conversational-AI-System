"""faster-whisper transcription. Models are loaded once per (size, device, compute type) and reused."""
from functools import lru_cache
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

MODEL_SIZES = ("tiny", "base", "small", "medium", "large-v3", "large-v3-turbo")
LANGUAGES = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}


class AsrConfig(BaseModel):
    model: Literal[MODEL_SIZES] = "small"  # type: ignore[valid-type]
    device: Literal["cpu", "cuda"] = "cpu"
    compute_type: Literal["int8", "int8_float16", "float16", "float32"] = "int8"
    language: Literal["en", "hi", "gu"] | None = Field(None, description="None = automatic detection")
    multilingual: bool = Field(True, description="Re-detect language per segment (helps code-mixed audio)")
    beam_size: int = Field(5, ge=1, le=10)
    batch_size: int = Field(1, ge=1, le=32, description=">1 uses batched inference")
    word_timestamps: bool = True


@lru_cache(maxsize=2)
def load_model(size: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel
    # default Hugging Face cache (~/.cache/huggingface/hub), shared with the other models
    return WhisperModel(size, device=device, compute_type=compute_type)


def transcribe(y: np.ndarray, cfg: AsrConfig, speech: list[dict] | None) -> dict:
    """Transcribe only the VAD speech regions; timestamps stay on the original timeline.

    speech=None transcribes everything; speech=[] (no speech found) returns no segments without running the model.
    """
    if speech == []:
        return {"language": cfg.language, "language_probability": None, "segments": []}

    model = load_model(cfg.model, cfg.device, cfg.compute_type)
    kw = dict(language=cfg.language, beam_size=cfg.beam_size, word_timestamps=cfg.word_timestamps)
    if cfg.batch_size > 1:
        from faster_whisper import BatchedInferencePipeline
        clips = speech or [{"start": 0.0, "end": len(y) / 16_000}]
        segs, info = BatchedInferencePipeline(model).transcribe(
            y, batch_size=cfg.batch_size, vad_filter=False, clip_timestamps=clips, **kw)
    else:
        clips = [t for s in speech for t in (s["start"], s["end"])] if speech else "0"
        segs, info = model.transcribe(y, clip_timestamps=clips, vad_filter=False,
                                      multilingual=cfg.multilingual and cfg.language is None, **kw)

    out = []
    for s in segs:
        out.append({
            "id": len(out),
            "start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(),
            # raw decoder statistics, not calibrated confidence
            "avg_logprob": round(s.avg_logprob, 4), "no_speech_prob": round(s.no_speech_prob, 4),
            "compression_ratio": round(s.compression_ratio, 3),
            "words": [{"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word,
                       "probability": round(w.probability, 4)} for w in (s.words or [])],
        })
    return {"language": info.language, "language_probability": round(info.language_probability, 4),
            "segments": [s for s in out if s["text"]]}
