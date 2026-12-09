import numpy as np

from app.services.alignment.align import assign_speakers, overlap_regions, relabel
from app.services.analytics.acoustic import analyze

SR = 16_000


def w(word, start, end):
    return {"word": f" {word}", "start": start, "end": end, "probability": 0.9}


SEG = {"id": 0, "start": 0.0, "end": 6.0, "text": "x", "avg_logprob": -0.2, "no_speech_prob": 0.01,
       "compression_ratio": 1.0,
       "words": [w("hello", 0.0, 0.5), w("there", 0.6, 1.0),       # A only
                 w("sorry", 2.0, 2.4),                             # A and B overlap
                 w("yes", 3.0, 3.5), w("sure", 3.6, 4.0),          # B only
                 w("hmm", 5.8, 6.0)]}                              # no turn, > 0.5 s from any → unknown

TURNS = [{"start": 0.0, "end": 2.5, "speaker": "spk_b"}, {"start": 1.9, "end": 4.2, "speaker": "spk_a"}]


def test_relabel_by_first_appearance():
    assert [t["speaker"] for t in relabel(TURNS)] == ["SPEAKER_1", "SPEAKER_2"]


def test_assign_split_overlap_ambiguous_unknown():
    out = assign_speakers([SEG], relabel(TURNS))
    assert [(s["speaker"], s["text"]) for s in out] == [
        ("SPEAKER_1", "hello there sorry"), ("SPEAKER_2", "yes sure"), (None, "hmm")]
    sorry = out[0]["words"][2]
    assert sorry["overlap"] and sorry["ambiguous"]
    assert out[0]["overlap"] and not out[1]["overlap"]
    assert out[2]["ambiguous"]
    assert [s["id"] for s in out] == [0, 1, 2]
    assert out[1]["start"] == 3.0 and out[1]["end"] == 4.0 and out[1]["avg_logprob"] == -0.2


def test_segment_without_words_uses_segment_overlap():
    seg = {**SEG, "words": [], "start": 3.0, "end": 4.0}
    assert assign_speakers([seg], relabel(TURNS))[0]["speaker"] == "SPEAKER_2"


def test_overlap_regions():
    assert overlap_regions(TURNS) == [{"start": 1.9, "end": 2.5}]
    assert overlap_regions([{"start": 0, "end": 1, "speaker": "a"}, {"start": 1, "end": 2, "speaker": "b"}]) == []


def _tone(freq, seconds):
    t = np.arange(int(seconds * SR)) / SR
    return (0.3 * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_acoustic_two_speakers():
    # A: 0-3 s at 120 Hz, silence 3-4 s, B: 4-6 s at 220 Hz, A again 6-8 s, B interrupts at 7.5 s
    y = np.concatenate([_tone(120, 3), np.zeros(SR, np.float32), _tone(220, 2), _tone(120, 2)])
    turns = [{"start": 0, "end": 3, "speaker": "A"}, {"start": 4, "end": 6, "speaker": "B"},
             {"start": 6, "end": 8, "speaker": "A"}, {"start": 7.5, "end": 8, "speaker": "B"}]
    segs = [{"start": 0, "end": 3, "text": "a b c d e f", "speaker": "A", "words": []},
            {"start": 4, "end": 6, "text": "g h", "speaker": "B", "words": []}]
    r = analyze(y, segs, turns, speech=[{"start": 0, "end": 3}, {"start": 4, "end": 8}])
    a, b = r["speakers"]["A"], r["speakers"]["B"]
    assert a["talk_time_s"] == 5.0 and b["talk_time_s"] == 2.5
    assert a["turns"] == 2 and b["turns"] == 2
    assert a["words"] == 6 and a["words_per_minute"] == 72.0
    assert abs(a["f0_median_hz"] - 120) < 5
    assert r["silence_s"] == 1.0 and r["pauses"]["count"] == 1
    assert r["overlap"]["total_s"] == 0.5
    assert r["possible_interruptions"] == [{"time": 7.5, "by": "B", "of": "A", "overlap_s": 0.5}]
    assert r["diarized"]


def test_acoustic_without_diarization_or_speech():
    r = analyze(np.zeros(SR * 2, np.float32), [], None, speech=[])
    assert r["speakers"] == {} and r["silence_s"] == 2.0 and not r["diarized"]
