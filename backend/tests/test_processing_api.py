import pytest

from app.core.db import SessionLocal
from app.models import Job
from app.services import pipeline
from app.workers import handlers, runner  # noqa: F401  registers process_audio
from tests.audio_fixtures import tone
from tests.conftest import make_user

FAKE = {"language": "en", "language_probability": 0.99, "segments": [
    {"id": 0, "start": 0.1, "end": 1.0, "text": "hello", "avg_logprob": -0.2, "no_speech_prob": 0.01,
     "compression_ratio": 1.1, "words": [{"start": 0.1, "end": 0.5, "word": " hello", "probability": 0.9}]},
    {"id": 1, "start": 1.0, "end": 1.9, "text": "world", "avg_logprob": -0.3, "no_speech_prob": 0.02,
     "compression_ratio": 1.1, "words": []},
]}


@pytest.fixture
def fake_asr(monkeypatch):
    calls = []

    def fake(y, cfg, speech):
        calls.append(speech)
        return FAKE
    monkeypatch.setattr(pipeline, "transcribe", fake)
    return calls


async def _upload(client, h, tmp_path):
    p = tone(tmp_path / "a.wav", seconds=2)
    r = await client.post("/api/audio/upload", headers=h, files={"file": ("a.wav", p.read_bytes())},
                          data={"consent": "true"})
    return r.json()["id"]


async def _process(client, h, rid, **params):
    r = await client.post("/api/audio/process", headers=h, json={"recording_id": rid, **params})
    assert r.status_code == 202, r.text
    assert await runner.run_once()
    return (await client.get(f"/api/jobs/{r.json()['id']}", headers=h)).json()


async def test_process_store_edit_export(client, auth, tmp_path, fake_asr):
    rid = await _upload(client, auth, tmp_path)
    job = await _process(client, auth, rid, vad_enabled=False)
    assert job["status"] == "succeeded", job
    assert [s["name"] for s in job["stages"]] == ["validation", "preprocessing", "quality", "asr", "acoustic_analytics"]
    assert all(s["status"] == "succeeded" and "seconds" in s for s in job["stages"])
    assert fake_asr == [None]

    tr = (await client.get(f"/api/transcripts/{rid}", headers=auth)).json()
    assert tr["version"] == 1 and tr["data"]["segments"][0]["text"] == "hello"
    assert tr["data"]["audio"]["channels"] == 2
    assert (await client.get(f"/api/recordings/{rid}/audio?kind=processed", headers=auth)).status_code == 200

    r = await client.patch(f"/api/transcripts/{rid}", headers=auth,
                           json={"version": 1, "segments": [{"id": 0, "text": "hallo"}]})
    seg = r.json()["data"]["segments"][0]
    assert r.json()["version"] == 2 and seg["text"] == "hallo" and seg["original_text"] == "hello" and seg["edited"]
    stale = await client.patch(f"/api/transcripts/{rid}", headers=auth, json={"version": 1, "segments": []})
    assert stale.status_code == 409

    for fmt, needle in [("srt", "00:00:00,100 --> 00:00:01,000"), ("vtt", "WEBVTT"), ("txt", "hallo"),
                        ("json", '"hallo"')]:
        r = await client.get(f"/api/transcripts/{rid}/export?format={fmt}", headers=auth)
        assert r.status_code == 200 and needle in r.text


async def test_vad_runs_and_silent_tone_has_no_speech(client, auth, tmp_path, fake_asr):
    rid = await _upload(client, auth, tmp_path)
    job = await _process(client, auth, rid)
    vad = next(s for s in job["stages"] if s["name"] == "vad")
    # a pure sine tone is not speech: ASR receives [] and must not hallucinate
    assert vad["output"]["segments"] == 0 and "no speech detected" in vad["warnings"]
    assert fake_asr == [[]]


async def test_corrupted_upload_fails_at_validation(client, auth):
    r = await client.post("/api/audio/upload", headers=auth, files={"file": ("x.mp3", b"garbage" * 50)},
                          data={"consent": "true"})
    job = await _process(client, auth, r.json()["id"])
    assert job["status"] == "failed" and "validation: AudioError" in job["error"]
    assert job["stages"][0]["status"] == "failed"


async def test_asr_failure_is_recorded(client, auth, tmp_path, monkeypatch):
    def boom(*a):
        raise MemoryError("CUDA out of memory")
    monkeypatch.setattr(pipeline, "transcribe", boom)
    rid = await _upload(client, auth, tmp_path)
    job = await _process(client, auth, rid, vad_enabled=False)
    assert job["status"] == "failed" and "out of memory" in job["error"]
    assert job["stages"][-1]["name"] == "asr" and job["stages"][-1]["status"] == "failed"


async def test_access_control_and_validation(client, auth, tmp_path, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "hf_token", "")
    rid = await _upload(client, auth, tmp_path)
    other = await make_user(client, email="b@example.com")
    assert (await client.post("/api/audio/process", headers=other, json={"recording_id": rid})).status_code == 404
    assert (await client.get(f"/api/transcripts/{rid}", headers=other)).status_code == 404
    assert (await client.get(f"/api/recordings/{rid}/audio", headers=other)).status_code == 404
    r = await client.post("/api/audio/process", headers=auth, json={"recording_id": rid, "diarization": True})
    assert r.json()["error"]["code"] == "diarization_unavailable"  # no HF_TOKEN in tests
    r = await client.post("/api/audio/process", headers=auth, json={"recording_id": rid, "asr": {"beam_size": 99}})
    assert r.status_code == 422
    assert (await client.get(f"/api/transcripts/{rid}", headers=auth)).status_code == 404


async def test_delete_removes_transcript(client, auth, tmp_path, fake_asr):
    rid = await _upload(client, auth, tmp_path)
    await _process(client, auth, rid, vad_enabled=False)
    assert (await client.delete(f"/api/recordings/{rid}", headers=auth)).status_code == 204
    async with SessionLocal() as db:
        from app.models import Transcript
        assert await db.get(Transcript, rid) is None


async def test_concurrent_jobs_each_processed_once(client, auth, tmp_path, fake_asr):
    rids = [await _upload(client, auth, tmp_path) for _ in range(3)]
    for rid in rids:
        await client.post("/api/audio/process", headers=auth, json={"recording_id": rid, "vad_enabled": False})
    import asyncio
    done = await asyncio.gather(*[runner.run_once() for _ in range(5)])
    assert sum(done) == 3
    async with SessionLocal() as db:
        from sqlalchemy import select
        jobs = (await db.scalars(select(Job))).all()
    assert {j.status for j in jobs} == {"succeeded"} and len(fake_asr) == 3


async def test_diarized_processing_rename_and_analytics(client, auth, tmp_path, fake_asr, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "hf_token", "test-token")
    monkeypatch.setattr(pipeline, "diarize", lambda y, cfg: [
        {"start": 0.0, "end": 1.0, "speaker": "spk_x"}, {"start": 0.9, "end": 2.0, "speaker": "spk_y"}])
    rid = await _upload(client, auth, tmp_path)
    job = await _process(client, auth, rid, vad_enabled=False, diarization=True, speakers={"num_speakers": 2})
    assert job["status"] == "succeeded", job
    names = [s["name"] for s in job["stages"]]
    assert names[-3:] == ["diarization", "alignment", "acoustic_analytics"]

    tr = (await client.get(f"/api/transcripts/{rid}", headers=auth)).json()
    assert [(s["speaker"], s["text"]) for s in tr["data"]["segments"]] == [("SPEAKER_1", "hello"), ("SPEAKER_2", "world")]

    r = await client.patch(f"/api/transcripts/{rid}", headers=auth,
                           json={"version": tr["version"], "speaker_names": {"SPEAKER_1": " Agent "}})
    assert r.json()["data"]["speaker_names"] == {"SPEAKER_1": "Agent"}
    bad = await client.patch(f"/api/transcripts/{rid}", headers=auth,
                             json={"version": r.json()["version"], "speaker_names": {"SPEAKER_9": "x"}})
    assert bad.json()["error"]["code"] == "unknown_speaker"
    srt = (await client.get(f"/api/transcripts/{rid}/export?format=srt", headers=auth)).text
    assert "Agent: hello" in srt

    a = (await client.get(f"/api/analytics/{rid}", headers=auth)).json()
    assert set(a["acoustic"]["speakers"]) == {"SPEAKER_1", "SPEAKER_2"}
    assert a["acoustic"]["overlap"]["total_s"] == 0.1 and a["speaker_names"] == {"SPEAKER_1": "Agent"}
    other = await make_user(client, email="c@example.com")
    assert (await client.get(f"/api/analytics/{rid}", headers=other)).status_code == 404


async def test_bad_speaker_range_rejected(client, auth, tmp_path):
    rid = await _upload(client, auth, tmp_path)
    r = await client.post("/api/audio/process", headers=auth,
                          json={"recording_id": rid, "speakers": {"min_speakers": 3, "max_speakers": 2}})
    assert r.status_code == 422
