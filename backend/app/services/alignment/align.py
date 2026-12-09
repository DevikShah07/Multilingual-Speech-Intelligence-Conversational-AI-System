"""Assign ASR words/segments to diarization speakers by timestamp overlap.

Rules (explicit rather than guessed):
- a word goes to the speaker whose turns overlap it most;
- if a second speaker overlaps it by >= OVERLAP_SHARE of the word, the word is flagged `overlap`;
- if the top two speakers are within AMBIGUITY_MARGIN of each other, it is flagged `ambiguous`;
- a word no turn touches gets the nearest turn within NEAREST_MAX_GAP seconds, else speaker None.
Segments are then split wherever the assigned speaker changes.
"""
from itertools import groupby

OVERLAP_SHARE = 0.3
AMBIGUITY_MARGIN = 0.2
NEAREST_MAX_GAP = 0.5


def relabel(turns: list[dict]) -> list[dict]:
    """Stable labels SPEAKER_1..N in order of first appearance."""
    order: dict[str, str] = {}
    for t in sorted(turns, key=lambda t: t["start"]):
        order.setdefault(t["speaker"], f"SPEAKER_{len(order) + 1}")
    return [{**t, "speaker": order[t["speaker"]]} for t in turns]


def _overlaps(start: float, end: float, turns: list[dict]) -> dict[str, float]:
    ov: dict[str, float] = {}
    for t in turns:
        d = min(end, t["end"]) - max(start, t["start"])
        if d > 0:
            ov[t["speaker"]] = ov.get(t["speaker"], 0.0) + d
    return ov


def _assign(start: float, end: float, turns: list[dict]) -> dict:
    dur = max(end - start, 1e-3)
    ov = sorted(_overlaps(start, end, turns).items(), key=lambda kv: -kv[1])
    if not ov:
        near = min(turns, key=lambda t: max(t["start"] - end, start - t["end"]), default=None)
        if near and max(near["start"] - end, start - near["end"]) <= NEAREST_MAX_GAP:
            return {"speaker": near["speaker"], "overlap": False, "ambiguous": True}
        return {"speaker": None, "overlap": False, "ambiguous": True}
    second = ov[1][1] if len(ov) > 1 else 0.0
    return {
        "speaker": ov[0][0],
        "overlap": second / dur >= OVERLAP_SHARE,
        "ambiguous": len(ov) > 1 and (ov[0][1] - second) / dur < AMBIGUITY_MARGIN,
    }


def assign_speakers(segments: list[dict], turns: list[dict]) -> list[dict]:
    out: list[dict] = []
    for seg in segments:
        if not seg.get("words"):
            out.append({**seg, **_assign(seg["start"], seg["end"], turns)})
            continue
        words = [{**w, **_assign(w["start"], w["end"], turns)} for w in seg["words"]]
        for spk, grp in groupby(words, key=lambda w: w["speaker"]):
            ws = list(grp)
            out.append({
                **{k: seg[k] for k in ("avg_logprob", "no_speech_prob", "compression_ratio") if k in seg},
                "start": ws[0]["start"], "end": ws[-1]["end"],
                "text": "".join(w["word"] for w in ws).strip(),
                "words": ws, "speaker": spk,
                "overlap": any(w["overlap"] for w in ws),
                "ambiguous": any(w["ambiguous"] for w in ws),
            })
    for i, s in enumerate(out):
        s["id"] = i
    return out


def overlap_regions(turns: list[dict]) -> list[dict]:
    """Time ranges where two or more speakers' turns are active."""
    events = sorted([(t["start"], 1) for t in turns] + [(t["end"], -1) for t in turns], key=lambda e: (e[0], e[1]))
    regions, active, start = [], 0, None
    for time, delta in events:
        active += delta
        if active >= 2 and start is None:
            start = time
        elif active < 2 and start is not None:
            if time > start:
                regions.append({"start": round(start, 3), "end": round(time, 3)})
            start = None
    return regions
