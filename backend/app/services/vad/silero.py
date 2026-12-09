"""Silero VAD on 16 kHz mono audio. Returns speech segments in seconds on the original timeline."""
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field

SR = 16_000


class VadConfig(BaseModel):
    threshold: float = Field(0.5, ge=0.05, le=0.95, description="Speech probability threshold")
    min_speech_ms: int = Field(250, ge=0, le=5000)
    min_silence_ms: int = Field(300, ge=0, le=5000)
    speech_pad_ms: int = Field(200, ge=0, le=2000, description="Padding added around each segment")


@lru_cache(maxsize=1)
def _model():
    from silero_vad import load_silero_vad
    return load_silero_vad()


def speech_segments(y: np.ndarray, cfg: VadConfig) -> list[dict]:
    import torch
    from silero_vad import get_speech_timestamps

    ts = get_speech_timestamps(
        torch.from_numpy(np.ascontiguousarray(y, dtype=np.float32)), _model(),
        threshold=cfg.threshold, sampling_rate=SR, min_speech_duration_ms=cfg.min_speech_ms,
        min_silence_duration_ms=cfg.min_silence_ms, speech_pad_ms=cfg.speech_pad_ms,
    )
    return [{"start": round(t["start"] / SR, 3), "end": round(t["end"] / SR, 3)} for t in ts]
