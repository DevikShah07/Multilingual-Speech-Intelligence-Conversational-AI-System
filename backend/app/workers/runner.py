"""Worker process: python -m app.workers.runner

Handlers are registered per job type by the service phases (audio processing in Phase 2, etc.).
"""
import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable

from app.core.db import SessionLocal
from app.models import Job
from app.workers import queue

log = logging.getLogger("worker")

# handler(job) -> result dict; raise to fail the job
Handler = Callable[[Job], Awaitable[dict]]
HANDLERS: dict[str, Handler] = {}


def handler(job_type: str):
    def deco(fn: Handler) -> Handler:
        HANDLERS[job_type] = fn
        return fn
    return deco


async def run_once() -> bool:
    """Claim and run one job. Returns False when the queue had nothing to do."""
    async with SessionLocal() as db:
        job = await queue.claim(db, list(HANDLERS))
    if not job:
        return False
    log.info("job %s (%s) started", job.id, job.type)
    try:
        result, error = await HANDLERS[job.type](job), None
    except Exception as e:  # job failure must not kill the worker
        log.exception("job %s failed", job.id)
        result, error = None, f"{type(e).__name__}: {e}"
    async with SessionLocal() as db:
        await queue.finish(db, job.id, result=result, error=error)
    return True


async def main(poll_seconds: float = 1.0) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            asyncio.get_running_loop().add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows: Ctrl+C raises KeyboardInterrupt instead
            pass
    async with SessionLocal() as db:
        n = await queue.requeue_stale(db)
    log.info("worker started, handlers=%s, requeued=%d", sorted(HANDLERS), n)
    while not stop.is_set():
        if not HANDLERS or not await run_once():
            try:
                await asyncio.wait_for(stop.wait(), poll_seconds)
            except TimeoutError:
                pass


if __name__ == "__main__":
    import sys

    import app.workers.handlers  # noqa: F401  registers job handlers
    if sys.platform == "win32":  # psycopg async needs the selector loop on Windows
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
