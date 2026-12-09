"""Entry point: python -m app.workers

A separate module so handlers register on the same runner module the loop uses
(running runner.py as __main__ would create a second copy with an empty registry).
"""
import asyncio
import sys

import app.workers.handlers  # noqa: F401  registers job handlers
from app.workers.runner import main

if sys.platform == "win32":  # psycopg async needs the selector loop on Windows
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
