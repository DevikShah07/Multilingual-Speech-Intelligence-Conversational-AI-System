from pathlib import Path

from tests.conftest import make_user

WAV_BYTES = b"RIFF\x24\x00\x00\x00WAVEfmt "  # content is not decoded in Phase 1, only stored


async def upload(client, headers, name="a.wav", data=WAV_BYTES, consent="true"):
    return await client.post("/api/audio/upload", headers=headers,
                             files={"file": (name, data)}, data={"consent": consent})


async def test_health(client):
    r = await client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"


async def test_register_login_me(client):
    h = await make_user(client)
    r = await client.get("/api/auth/me", headers=h)
    assert r.json()["email"] == "a@example.com"


async def test_duplicate_register_and_bad_login(client):
    await make_user(client)
    r = await client.post("/api/auth/register", json={"email": "A@example.com", "password": "password123"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"
    r = await client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrongpass1"})
    assert r.status_code == 401


async def test_requires_auth(client):
    r = await client.get("/api/recordings")
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    r = await client.get("/api/recordings", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


async def test_validation_error_shape(client):
    r = await client.post("/api/auth/register", json={"email": "not-an-email", "password": "x"})
    body = r.json()
    assert r.status_code == 422 and body["error"]["code"] == "validation_error"
    assert all("input" not in d for d in body["error"]["details"])


async def test_upload_list_get_delete(client, auth):
    r = await upload(client, auth)
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["size_bytes"] == len(WAV_BYTES) and rec["consent"] and rec["retention_until"]
    assert [x["id"] for x in (await client.get("/api/recordings", headers=auth)).json()] == [rec["id"]]

    from app.core.config import get_settings
    folder = get_settings().recordings_dir / rec["id"]
    assert folder.exists()
    assert (await client.delete(f"/api/recordings/{rec['id']}", headers=auth)).status_code == 204
    assert not folder.exists()
    assert (await client.get(f"/api/recordings/{rec['id']}", headers=auth)).status_code == 404


async def test_upload_rejections(client, auth):
    assert (await upload(client, auth, name="a.txt")).json()["error"]["code"] == "unsupported_format"
    assert (await upload(client, auth, data=b"")).json()["error"]["code"] == "empty_file"
    assert (await upload(client, auth, consent="false")).json()["error"]["code"] == "consent_required"
    big = b"0" * (3 << 20)  # MAX_UPLOAD_MB=1 in tests
    r = await upload(client, auth, data=big)
    assert r.status_code == 413
    from app.core.config import get_settings
    assert list(Path(get_settings().recordings_dir).iterdir()) == []  # nothing left behind


async def test_other_user_cannot_access_recording(client, auth):
    rid = (await upload(client, auth)).json()["id"]
    other = await make_user(client, email="b@example.com")
    assert (await client.get(f"/api/recordings/{rid}", headers=other)).status_code == 404
    assert (await client.delete(f"/api/recordings/{rid}", headers=other)).status_code == 404
    assert (await client.get("/api/recordings", headers=other)).json() == []
    assert (await client.get(f"/api/recordings/{rid}", headers=auth)).status_code == 200
