"""Measured conversation and acoustic statistics (signal processing only, no semantic inference).

Pitch/energy are reported as measurements; nothing here infers emotion.
"""
import numpy as np

from app.services.alignment.align import overlap_regions

SR = 16_000
MIN_PAUSE = 0.3          # seconds of silence counted as a pause
INTERRUPT_MIN_OVERLAP = 0.2


def _merge(iv: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for s, e in sorted(iv):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e) for s, e in out]


def _total(iv) -> float:
    return sum(e - s for s, e in iv)


def _pitch_energy(y: np.ndarray, regions: list[tuple[float, float]]) -> dict:
    import librosa

    clips = [y[int(s * SR):int(e * SR)] for s, e in regions if e - s >= 0.1]
    if not clips:
        return {"f0_median_hz": None, "f0_std_hz": None, "energy_mean_db": None, "energy_std_db": None}
    x = np.concatenate(clips)
    rms = librosa.feature.rms(y=x, frame_length=1024, hop_length=320)[0]
    db = 20 * np.log10(np.maximum(rms, 1e-10))
    f0 = librosa.yin(x, fmin=65, fmax=400, sr=SR, frame_length=1024, hop_length=320)
    n = min(len(f0), len(db))
    active = db[:n] > np.max(db) - 30  # shortcut: energy gate instead of pYIN voicing (pYIN is too slow on CPU)
    voiced, loud = f0[:n][active], db[:n][active]  # pauses inside a turn would otherwise dominate the spread
    return {
        "f0_median_hz": round(float(np.median(voiced)), 1) if voiced.size else None,
        "f0_std_hz": round(float(np.std(voiced)), 1) if voiced.size else None,
        "energy_mean_db": round(float(np.mean(loud)), 2) if loud.size else None,
        "energy_std_db": round(float(np.std(loud)), 2) if loud.size else None,
    }


def analyze(y: np.ndarray, segments: list[dict], turns: list[dict] | None,
            speech: list[dict] | None) -> dict:
    duration = len(y) / SR
    # without diarization, every segment belongs to one unknown speaker
    turns = turns or [{"start": s["start"], "end": s["end"], "speaker": s.get("speaker") or "UNKNOWN"}
                      for s in segments]
    speakers = sorted({t["speaker"] for t in turns})

    speech_iv = _merge([(s["start"], s["end"]) for s in (speech if speech is not None else turns)])
    gaps = [(a[1], b[0]) for a, b in zip(speech_iv, speech_iv[1:]) if b[0] - a[1] >= MIN_PAUSE]
    overlaps = overlap_regions(turns)
    total_talk = _total(_merge([(t["start"], t["end"]) for t in turns]))

    # speaker turns: consecutive turns by the same speaker count as one turn
    ordered = sorted(turns, key=lambda t: t["start"])
    turn_counts = {s: 0 for s in speakers}
    prev = None
    for t in ordered:
        if t["speaker"] != prev:
            turn_counts[t["speaker"]] += 1
        prev = t["speaker"]

    interruptions = []
    for a in ordered:
        for b in ordered:
            if b["speaker"] != a["speaker"] and a["start"] < b["start"] < a["end"] \
                    and min(a["end"], b["end"]) - b["start"] >= INTERRUPT_MIN_OVERLAP:
                interruptions.append({"time": round(b["start"], 3), "by": b["speaker"], "of": a["speaker"],
                                      "overlap_s": round(min(a["end"], b["end"]) - b["start"], 3)})

    per_speaker = {}
    for spk in speakers:
        iv = _merge([(t["start"], t["end"]) for t in turns if t["speaker"] == spk])
        talk = _total(iv)
        words = sum(len(s.get("words") or s["text"].split()) for s in segments if (s.get("speaker") or "UNKNOWN") == spk)
        others = total_talk - talk
        per_speaker[spk] = {
            "talk_time_s": round(talk, 2),
            "talk_share": round(talk / total_talk, 4) if total_talk else 0.0,
            "talk_to_listen_ratio": round(talk / others, 3) if others > 0 else None,
            "turns": turn_counts[spk],
            "words": words,
            "words_per_minute": round(words / (talk / 60), 1) if talk > 0 else None,
            **_pitch_energy(y, iv),
        }

    silence = max(duration - _total(speech_iv), 0.0)
    return {
        "duration_s": round(duration, 2),
        "speakers": per_speaker,
        "diarized": any(s.get("speaker") for s in segments),
        "silence_s": round(silence, 2),
        "silence_ratio": round(silence / duration, 4) if duration else 0.0,
        "pauses": {"count": len(gaps), "per_minute": round(len(gaps) / (duration / 60), 2) if duration else 0.0,
                   "mean_s": round(float(np.mean([e - s for s, e in gaps])), 2) if gaps else 0.0,
                   "min_pause_s": MIN_PAUSE},
        "overlap": {"total_s": round(_total(_merge([(o["start"], o["end"]) for o in overlaps])), 2),
                    "regions": overlaps},
        "possible_interruptions": interruptions,
        "notes": ["Pitch (YIN f0) and energy are signal measurements, not emotion estimates.",
                  "Interruptions are timing-based candidates (overlap >= 0.2 s), not confirmed interruptions."],
    }
