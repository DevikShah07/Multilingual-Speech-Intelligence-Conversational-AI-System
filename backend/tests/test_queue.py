import asyncio

from app.core.db import SessionLocal
from app.models import Job
from app.workers import queue, runner
from tests.conftest import make_user


async def _user_id(client):
    h = await make_user(client)
    return (await client.get("/api/auth/me", headers=h)).json()["id"], h


async def test_concurrent_claims_never_share_a_job(client):
    uid, _ = await _user_id(client)
    async with SessionLocal() as db:
        for i in range(5):
            await queue.enqueue(db, owner_id=uid, type="t", params={"i": i})

    async def claim_one():
        async with SessionLocal() as db:
            j = await queue.claim(db, ["t"])
            return j.id if j else None

    ids = await asyncio.gather(*[claim_one() for _ in range(8)])
    got = [i for i in ids if i]
    assert len(got) == 5 and len(set(got)) == 5


async def test_runner_success_failure_and_job_api(client):
    uid, h = await _user_id(client)

    @runner.handler("ok")
    async def ok(job: Job):
        return {"echo": job.params["x"]}

    @runner.handler("boom")
    async def boom(job: Job):
        raise RuntimeError("model crashed")

    try:
        async with SessionLocal() as db:
            j1 = await queue.enqueue(db, owner_id=uid, type="ok", params={"x": 1})
            j2 = await queue.enqueue(db, owner_id=uid, type="boom")
        assert await runner.run_once() and await runner.run_once()
        assert not await runner.run_once()

        r1 = (await client.get(f"/api/jobs/{j1.id}", headers=h)).json()
        r2 = (await client.get(f"/api/jobs/{j2.id}", headers=h)).json()
        assert r1["status"] == "succeeded" and r1["result"] == {"echo": 1}
        assert r2["status"] == "failed" and "model crashed" in r2["error"]

        other = await make_user(client, email="b@example.com")
        assert (await client.get(f"/api/jobs/{j1.id}", headers=other)).status_code == 404
    finally:
        runner.HANDLERS.pop("ok", None)
        runner.HANDLERS.pop("boom", None)


async def test_requeue_stale(client):
    uid, _ = await _user_id(client)
    async with SessionLocal() as db:
        await queue.enqueue(db, owner_id=uid, type="t")
        await queue.claim(db, ["t"])
        assert await queue.requeue_stale(db) == 1
        assert (await queue.claim(db, ["t"])) is not None
