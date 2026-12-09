"""Transcript exports: JSON, TXT, SRT, VTT."""
import json


def _ts(sec: float, sep: str) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _label(seg: dict, speakers: dict) -> str:
    spk = seg.get("speaker")
    return f"{speakers.get(spk, spk)}: " if spk else ""


def export(data: dict, fmt: str) -> tuple[str, str]:
    """Returns (body, media type)."""
    segs, speakers = data.get("segments", []), data.get("speaker_names", {})
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, indent=2), "application/json"
    if fmt == "txt":
        lines = [f"[{_ts(s['start'], '.')[:-4]}] {_label(s, speakers)}{s['text']}" for s in segs]
        return "\n".join(lines) + "\n", "text/plain"
    if fmt == "srt":
        blocks = [f"{i}\n{_ts(s['start'], ',')} --> {_ts(s['end'], ',')}\n{_label(s, speakers)}{s['text']}"
                  for i, s in enumerate(segs, 1)]
        return "\n\n".join(blocks) + "\n", "application/x-subrip"
    if fmt == "vtt":
        blocks = [f"{_ts(s['start'], '.')} --> {_ts(s['end'], '.')}\n{_label(s, speakers)}{s['text']}" for s in segs]
        return "WEBVTT\n\n" + "\n\n".join(blocks) + "\n", "text/vtt"
    raise ValueError(fmt)
