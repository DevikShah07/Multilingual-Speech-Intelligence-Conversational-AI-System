"""Real pyannote run on a two-voice dialogue synthesised with Windows SAPI (known turn boundaries).

Run with: uv run pytest -m real_model -s tests/test_diarization_real.py
Needs HF_TOKEN in .env and accepted terms for pyannote/speaker-diarization-community-1.
"""
import shutil
import subprocess
import sys

import pytest

from app.core.config import get_settings
from app.services.alignment.align import relabel
from app.services.audio.preprocess import load, to_pcm16k
from app.services.diarization.pyannote import DiarizationConfig, diarize

pytestmark = pytest.mark.real_model

LINES = [
    "Good morning, thank you for calling customer support. How can I help you today?",
    "Hi, I placed an order last week and it still has not arrived. Can you check it for me?",
    "Of course. Please share your order number and I will look into the delivery status right away.",
    "Sure, the order number is four five seven two. I really need it before the weekend.",
]


@pytest.fixture(scope="module")
def dialogue(tmp_path_factory):
    if sys.platform != "win32" or not shutil.which("powershell"):
        pytest.skip("needs Windows SAPI")
    if not get_settings().hf_token:
        pytest.skip("HF_TOKEN not set")
    d = tmp_path_factory.mktemp("dlg")
    raw = d / "raw.wav"
    lines = ";".join(f"'{t}'" for t in LINES)
    # alternate two installed voices with a 0.8 s gap; print each line's start/end from the bookmarks
    ps = f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = @($s.GetInstalledVoices() | Where-Object Enabled | ForEach-Object {{ $_.VoiceInfo.Name }})
if ($voices.Count -lt 2) {{ Write-Output 'ONEVOICE'; exit 0 }}
$s.SetOutputToWaveFile('{raw}')
$b = New-Object System.Speech.Synthesis.PromptBuilder
$lines = @({lines}); $i = 0
foreach ($l in $lines) {{ $b.StartVoice($voices[$i % 2]); $b.AppendText($l); $b.EndVoice(); $b.AppendBreak([TimeSpan]::FromMilliseconds(800)); $i++ }}
$s.Speak($b); $s.Dispose()
"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120)
    if "ONEVOICE" in r.stdout:
        pytest.skip("only one SAPI voice installed")
    r.check_returncode()
    out = d / "dlg16k.wav"
    to_pcm16k(raw, out)
    return out


def test_pyannote_two_voices(dialogue):
    from app.services.vad.silero import VadConfig, speech_segments

    y = load(dialogue)
    turns = relabel(diarize(y, DiarizationConfig()))
    # reference: VAD speech regions grouped into the 4 sentences, speakers alternate A, B, A, B
    speech = speech_segments(y, VadConfig(min_silence_ms=600))
    print(f"\nduration={len(y)/16000:.1f}s vad_regions={len(speech)} turns={turns}")
    assert len(speech) == 4, "reference construction assumes one VAD region per sentence"

    from pyannote.core import Annotation, Segment
    from pyannote.metrics.diarization import DiarizationErrorRate

    ref, hyp = Annotation(), Annotation()
    for i, s in enumerate(speech):
        ref[Segment(s["start"], s["end"])] = "AB"[i % 2]
    for t in turns:
        hyp[Segment(t["start"], t["end"])] = t["speaker"]
    der = DiarizationErrorRate(collar=0.25)(ref, hyp)
    print(f"speakers_found={len({t['speaker'] for t in turns})} DER(collar 0.25 s)={der:.3f}")
    assert len({t["speaker"] for t in turns}) == 2
    assert der < 0.2
