"""Pipeline A: validate → preprocess → quality → VAD → ASR → diarization → alignment → acoustic analytics.

Each stage records input/output summaries, config, model, timing and status for the Pipeline Inspector.
Blocking model work runs in a thread so the worker's event loop stays responsive.
"""
import asyncio
import time
from pathlib import Path

from pydantic import BaseModel, Field

from app.services.alignment.align import assign_speakers, overlap_regions, relabel
from app.services.analytics.acoustic import analyze
from app.services.asr.whisper import AsrConfig, transcribe
from app.services.audio.preprocess import load, probe, quality, to_pcm16k
from app.services.diarization.pyannote import DiarizationConfig, diarize
from app.services.vad.silero import VadConfig, speech_segments


class ProcessConfig(BaseModel):
    asr: AsrConfig = Field(default_factory=AsrConfig)
    vad: VadConfig = Field(default_factory=VadConfig)
    vad_enabled: bool = True
    normalize: bool = False
    noise_reduction: bool = False
    diarization: bool = False
    speakers: DiarizationConfig = Field(default_factory=DiarizationConfig)


class StageFailed(Exception):
    def __init__(self, stages: list, cause: Exception):
        super().__init__(f"{stages[-1]['name']}: {type(cause).__name__}: {cause}")
        self.stages = stages


async def run(original: Path, cfg: ProcessConfig) -> tuple[dict, list]:
    stages: list[dict] = []

    async def stage(name: str, fn, *, input: dict, config: dict | None = None, model: str | None = None):
        t = time.perf_counter()
        rec = {"name": name, "input": input, "config": config or {}, "model": model, "status": "running",
               "warnings": []}
        stages.append(rec)
        try:
            out = await asyncio.to_thread(fn)
        except Exception as e:
            rec.update(status="failed", error=f"{type(e).__name__}: {e}",
                       seconds=round(time.perf_counter() - t, 3))
            raise StageFailed(stages, e) from e
        rec.update(status="succeeded", seconds=round(time.perf_counter() - t, 3))
        return rec, out

    processed = original.with_name("processed_16k.wav")
    _, meta = await stage("validation", lambda: probe(original), input={"file": original.name})
    stages[-1]["output"] = meta
    await stage("preprocessing", lambda: to_pcm16k(original, processed, normalize=cfg.normalize,
                                                    noise_reduction=cfg.noise_reduction),
                input=meta, config={"normalize": cfg.normalize, "noise_reduction": cfg.noise_reduction,
                                    "target": "16 kHz mono PCM s16le"}, model="ffmpeg")
    y = await asyncio.to_thread(load, processed)
    q_rec, q = await stage("quality", lambda: quality(y), input={"samples": int(y.size)})
    q_rec.update(output=q.__dict__, warnings=q.warnings)

    speech = None
    if cfg.vad_enabled:
        v_rec, speech = await stage("vad", lambda: speech_segments(y, cfg.vad), input={"seconds": len(y) / 16_000},
                                    config=cfg.vad.model_dump(), model="silero-vad")
        total = sum(s["end"] - s["start"] for s in speech)
        v_rec["output"] = {"segments": len(speech), "speech_seconds": round(total, 2)}
        if not speech:
            v_rec["warnings"].append("no speech detected")

    a_rec, asr = await stage("asr", lambda: transcribe(y, cfg.asr, speech),
                             input={"speech_regions": None if speech is None else len(speech)},
                             config=cfg.asr.model_dump(), model=f"faster-whisper/{cfg.asr.model}")
    a_rec["output"] = {"segments": len(asr["segments"]), "language": asr["language"],
                       "language_probability": asr["language_probability"]}
    a_rec["rtf"] = round(a_rec["seconds"] / max(meta["duration_s"], 1e-6), 3)

    segments, turns = asr["segments"], None
    if cfg.diarization:
        d_rec, raw = await stage("diarization", lambda: diarize(y, cfg.speakers), input={"seconds": len(y) / 16_000},
                                 config=cfg.speakers.model_dump(), model="pyannote/speaker-diarization-community-1")
        turns = relabel(raw)
        d_rec["output"] = {"speakers": len({t["speaker"] for t in turns}), "turns": len(turns),
                           "overlap_regions": len(overlap_regions(turns))}
        d_rec["rtf"] = round(d_rec["seconds"] / max(meta["duration_s"], 1e-6), 3)
        al_rec, segments = await stage("alignment", lambda: assign_speakers(asr["segments"], turns),
                                       input={"segments": len(asr["segments"]), "turns": len(turns)})
        al_rec["output"] = {"segments": len(segments),
                            "overlap_segments": sum(s["overlap"] for s in segments),
                            "ambiguous_segments": sum(s["ambiguous"] for s in segments)}
        if any(s["speaker"] is None for s in segments):
            al_rec["warnings"].append("some words fall outside every speaker turn (speaker unknown)")

    ac_rec, acoustic = await stage("acoustic_analytics", lambda: analyze(y, segments, turns, speech),
                                   input={"segments": len(segments)}, model="librosa")
    ac_rec["output"] = {"speakers": len(acoustic["speakers"]), "silence_s": acoustic["silence_s"],
                        "overlap_s": acoustic["overlap"]["total_s"]}

    transcript = {
        **asr,
        "segments": segments,
        "speaker_turns": turns,
        "acoustic": acoustic,
        "audio": {**meta, "quality": q.__dict__},
        "speech_segments": speech,
        "config": cfg.model_dump(),
        "speaker_names": {},
    }
    return transcript, stages
