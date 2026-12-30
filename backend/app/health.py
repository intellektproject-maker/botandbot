"""`python -m app.health`: the container health check. It checks whichever roles this container runs."""
import os
import sys
import time
import urllib.request
from pathlib import Path


def running(words: str) -> bool:
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if words in p.read_bytes().replace(b"\0", b" ").decode(errors="ignore"):
                return True
        except OSError:  # the process ended while we looked
            continue
    return False


def main() -> int:
    beat = Path("/tmp/worker-alive")  # noqa: S108 # nosec B108 - written by the worker
    if running("app.workers") and not (beat.exists() and time.time() - beat.stat().st_mtime < 300):
        print("The worker has not reported for five minutes.")
        return 1
    if running("uvicorn"):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{os.environ.get('PORT', '8000')}/health/ready", timeout=4) as r:  # nosec B310 - a fixed local address
                return 0 if r.status == 200 else 1
        except OSError as e:
            print(e)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
