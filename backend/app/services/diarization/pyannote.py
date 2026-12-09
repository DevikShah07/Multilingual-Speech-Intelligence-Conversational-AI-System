"""pyannote.audio speaker diarization on CPU. Returns speaker turns (overlapping turns kept)."""
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field, model_validator

from app.core.config import get_settings

MODEL = "pyannote/speaker-diarization-community-1"


class DiarizationUnavailable(Exception):
    pass


class DiarizationConfig(BaseModel):
    num_speakers: int | None = Field(None, ge=1, le=20, description="Exact count; None = estimate automatically")
    min_speakers: int | None = Field(None, ge=1, le=20)
    max_speakers: int | None = Field(None, ge=1, le=20)

    @model_validator(mode="after")
    def _range(self):
        if self.min_speakers and self.max_speakers and self.min_speakers > self.max_speakers:
            raise ValueError("min_speakers must be <= max_speakers")
        return self


def check_available() -> None:
    if not get_settings().hf_token:
        raise DiarizationUnavailable(
            "Speaker diarization needs HF_TOKEN in .env and accepted terms for " + MODEL)


@lru_cache(maxsize=1)
def _pipeline():
    check_available()
    import torch
    from pyannote.audio import Pipeline

    p = Pipeline.from_pretrained(MODEL, token=get_settings().hf_token)
    p.to(torch.device("cpu"))  # GPU is reserved for the LLM
    return p


def diarize(y: np.ndarray, cfg: DiarizationConfig, sr: int = 16_000) -> list[dict]:
    import torch

    kw = {k: v for k, v in cfg.model_dump().items() if v is not None}
    # in-memory waveform avoids pyannote's own file decoding (torchcodec)
    out = _pipeline()({"waveform": torch.from_numpy(y).unsqueeze(0), "sample_rate": sr}, **kw)
    ann = getattr(out, "speaker_diarization", out)  # pyannote 4 returns DiarizeOutput, 3.x an Annotation
    return [{"start": round(t.start, 3), "end": round(t.end, 3), "speaker": str(spk)}
            for t, _, spk in ann.itertracks(yield_label=True)]
