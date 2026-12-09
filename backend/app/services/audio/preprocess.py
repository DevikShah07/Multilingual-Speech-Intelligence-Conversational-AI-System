"""Decode any supported audio/video into 16 kHz mono PCM with FFmpeg, and measure basic quality with NumPy/Librosa."""
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 16_000


class AudioError(Exception):
    """Input is empty, corrupted, has no audio stream, or cannot be decoded."""


def _tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"{name} not found on PATH (install FFmpeg)")
    return path


def probe(path: Path) -> dict:
    """Duration, sample rate, channels and codec of the first audio stream."""
    if not path.exists() or path.stat().st_size == 0:
        raise AudioError("File is empty")
    r = subprocess.run(
        [_tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    if r.returncode != 0:
        raise AudioError(f"Unreadable or corrupted file: {r.stderr.strip()[:300]}")
    info = json.loads(r.stdout or "{}")
    audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not audio:
        raise AudioError("File has no audio stream")
    duration = float(audio.get("duration") or info.get("format", {}).get("duration") or 0)
    return {
        "duration_s": round(duration, 3),
        "sample_rate": int(audio.get("sample_rate") or 0),
        "channels": int(audio.get("channels") or 0),
        "codec": audio.get("codec_name"),
        "container": info.get("format", {}).get("format_name"),
        "has_video": any(s.get("codec_type") == "video" for s in info.get("streams", [])),
    }


def to_pcm16k(src: Path, dst: Path, *, normalize: bool = False, noise_reduction: bool = False) -> None:
    """Extract audio (video too), downmix to mono, resample to 16 kHz, 16-bit PCM WAV."""
    filters = []
    if noise_reduction:
        filters.append("afftdn")  # optional: can remove useful speech, so off by default
    if normalize:
        filters.append("loudnorm=I=-23:TP=-2:LRA=11")  # EBU R128 loudness normalisation
    cmd = [_tool("ffmpeg"), "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", str(SR)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += ["-c:a", "pcm_s16le", str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not dst.exists() or dst.stat().st_size <= 44:
        raise AudioError(f"Could not decode audio: {r.stderr.strip()[:300]}")


def load(path: Path) -> np.ndarray:
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if sr != SR or y.ndim != 1:
        raise AudioError(f"Expected 16 kHz mono, got {sr} Hz with shape {y.shape}")
    return y


@dataclass
class Quality:
    peak_dbfs: float
    rms_dbfs: float
    clipping_ratio: float
    silent: bool
    warnings: list[str]


def _db(x: float) -> float:
    return round(float(20 * np.log10(max(x, 1e-10))), 2)


def quality(y: np.ndarray) -> Quality:
    """Signal-level checks. Thresholds are heuristics, reported as warnings rather than rejections."""
    if y.size == 0:
        raise AudioError("Decoded audio is empty")
    peak, rms = float(np.max(np.abs(y))), float(np.sqrt(np.mean(y**2)))
    clipping = float(np.mean(np.abs(y) >= 0.999))
    warnings = []
    if clipping > 0.001:
        warnings.append(f"clipping: {clipping:.2%} of samples at full scale")
    if _db(rms) < -50:
        warnings.append("very low level or silent audio")
    elif _db(rms) < -35:
        warnings.append("low recording level")
    if y.size < SR // 2:
        warnings.append("shorter than 0.5 s")
    return Quality(_db(peak), _db(rms), round(clipping, 6), _db(rms) < -50, warnings)
