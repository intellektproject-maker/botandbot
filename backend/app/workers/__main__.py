"""`python -m app.workers` runs forever. `python -m app.workers --once` runs each job one time, for cron."""
import logging
import signal
import sys
import threading
import time
from pathlib import Path

from ..main import setup_logging
from .jobs import JOBS

log = logging.getLogger("shop.worker")
stop = threading.Event()
HEARTBEAT = Path("/tmp/worker-alive")  # noqa: S108 # nosec B108 - read by the container health check


def run(name: str) -> None:
    try:
        started = time.monotonic()
        n = JOBS[name][0]()
        if n:
            log.info("%s handled %s in %.1fs", name, n, time.monotonic() - started)
    except Exception:
        log.exception("Job %s failed", name)


def main() -> None:
    setup_logging()
    if "--once" in sys.argv:
        for name in JOBS:
            run(name)
        return
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: stop.set())
    due = dict.fromkeys(JOBS, 0.0)
    log.info("Worker started with %s jobs", len(JOBS))
    while not stop.is_set():
        for name, (_, every) in JOBS.items():
            if stop.is_set():
                break
            if time.monotonic() >= due[name]:
                run(name)
                due[name] = time.monotonic() + every
        HEARTBEAT.touch()
        stop.wait(2)
    log.info("Worker stopped")


main()
