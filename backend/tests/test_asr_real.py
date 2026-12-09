"""Real-model integration test: Silero VAD + faster-whisper small INT8 on CPU.

Speech is synthesised with the Windows SAPI voice so the test has a known reference text.
Run with: uv run pytest -m real_model -s
"""
import shutil
import subprocess
import sys

import jiwer
import pytest

from app.services.asr.whisper import AsrConfig, transcribe
from app.services.audio.preprocess import load, to_pcm16k
from app.services.vad.silero import VadConfig, speech_segments

pytestmark = pytest.mark.real_model

REF = "Good morning. Please share your order number so that I can check the delivery status."


@pytest.fixture(scope="module")
def speech_wav(tmp_path_factory):
    if sys.platform != "win32" or not shutil.which("powershell"):
        pytest.skip("needs Windows SAPI to synthesise reference speech")
    d = tmp_path_factory.mktemp("sapi")
    raw = d / "raw.wav"
    # 1.5 s of leading silence tests that timestamps stay on the original timeline
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{raw}'); $b = New-Object System.Speech.Synthesis.PromptBuilder; "
          f"$b.AppendBreak([TimeSpan]::FromMilliseconds(1500)); $b.AppendText('{REF}'); $s.Speak($b); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=60)
    out = d / "speech16k.wav"
    to_pcm16k(raw, out)
    return out


def test_vad_and_whisper_small_int8_cpu(speech_wav):
    y = load(speech_wav)
    speech = speech_segments(y, VadConfig())
    assert speech and speech[0]["start"] >= 1.0, speech

    res = transcribe(y, AsrConfig(model="small", language=None), speech)
    hyp = " ".join(s["text"] for s in res["segments"])
    norm = jiwer.Compose([jiwer.ToLowerCase(), jiwer.RemovePunctuation(), jiwer.RemoveMultipleSpaces(),
                          jiwer.Strip(), jiwer.ReduceToListOfListOfWords()])
    wer = jiwer.wer(REF, hyp, reference_transform=norm, hypothesis_transform=norm)
    print(f"\nlanguage={res['language']} p={res['language_probability']} WER={wer:.3f}\nhyp={hyp}")
    assert res["language"] == "en"
    assert res["segments"][0]["start"] >= 1.0  # original timeline preserved
    assert res["segments"][0]["words"], "word timestamps missing"
    assert wer < 0.2
