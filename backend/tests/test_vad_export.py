import numpy as np

from app.services.transcripts.export import export
from app.services.vad.silero import VadConfig, speech_segments

DATA = {
    "segments": [
        {"id": 0, "start": 0.0, "end": 8.0, "text": "Good morning, how can I help you?", "speaker": "SPEAKER_00"},
        {"id": 1, "start": 8.0, "end": 3725.5, "text": "मुझे मेरे ऑर्डर के बारे में जानकारी चाहिए।"},
    ],
    "speaker_names": {"SPEAKER_00": "Agent"},
}


def test_vad_silence_and_noise_have_no_speech():
    assert speech_segments(np.zeros(16000 * 2, dtype=np.float32), VadConfig()) == []
    noise = (np.random.default_rng(0).standard_normal(16000 * 2) * 0.01).astype(np.float32)
    assert speech_segments(noise, VadConfig(threshold=0.6)) == []


def test_srt_vtt_txt():
    srt, _ = export(DATA, "srt")
    assert srt.startswith("1\n00:00:00,000 --> 00:00:08,000\nAgent: Good morning")
    assert "01:02:05,500" in srt
    vtt, _ = export(DATA, "vtt")
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:08.000")
    txt, _ = export(DATA, "txt")
    assert "मुझे" in txt and txt.splitlines()[0].startswith("[00:00:00] Agent:")
