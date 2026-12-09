import numpy as np
import pytest

from app.services.audio.preprocess import AudioError, load, probe, quality, to_pcm16k
from tests.audio_fixtures import silence, tone, video


def test_stereo_mp3_to_16k_mono(tmp_path):
    src = tone(tmp_path / "a.mp3", rate=44100, channels=2)
    meta = probe(src)
    assert meta["channels"] == 2 and meta["sample_rate"] == 44100 and abs(meta["duration_s"] - 2) < 0.1
    to_pcm16k(src, tmp_path / "out.wav")
    y = load(tmp_path / "out.wav")
    assert y.ndim == 1 and abs(len(y) / 16000 - 2) < 0.1


@pytest.mark.parametrize("ext", ["wav", "flac", "m4a"])
def test_formats(tmp_path, ext):
    src = tone(tmp_path / f"a.{ext}")
    to_pcm16k(src, tmp_path / "out.wav", normalize=True, noise_reduction=True)
    assert load(tmp_path / "out.wav").size > 16000


def test_video_audio_extraction(tmp_path):
    src = video(tmp_path / "v.mp4")
    assert probe(src)["has_video"]
    to_pcm16k(src, tmp_path / "out.wav")
    assert load(tmp_path / "out.wav").size > 8000


def test_rejects_video_without_audio(tmp_path):
    with pytest.raises(AudioError, match="no audio stream"):
        probe(video(tmp_path / "v.mp4", with_audio=False))


def test_rejects_corrupted_and_empty(tmp_path):
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"RIFF....not really audio" * 10)
    with pytest.raises(AudioError):
        probe(bad)
    empty = tmp_path / "empty.wav"
    empty.write_bytes(b"")
    with pytest.raises(AudioError, match="empty"):
        probe(empty)


def test_quality_flags():
    clipped = np.clip(np.sin(np.linspace(0, 400, 16000)) * 3, -1, 1).astype(np.float32)
    assert any("clipping" in w for w in quality(clipped).warnings)
    q = quality(np.zeros(16000, dtype=np.float32))
    assert q.silent and any("silent" in w for w in q.warnings)
    ok = (np.sin(np.linspace(0, 400, 16000)) * 0.3).astype(np.float32)
    assert quality(ok).warnings == []


def test_silence_file(tmp_path):
    to_pcm16k(silence(tmp_path / "s.wav"), tmp_path / "out.wav")
    assert quality(load(tmp_path / "out.wav")).silent
