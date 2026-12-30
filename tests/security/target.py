"""A copy of the test API for scanners: its own database, stand-ins for Razorpay and Shiprocket, and no request limits, so that a scan reaches the
code behind them (the limits have their own tests). Run by scripts/attack-test.sh. Never point a scanner at a system that is not ours.
Prints the cookie and the page token of a signed-in owner, because most of the code is behind a sign-in."""
import os
import sys
import threading
import time
from pathlib import Path

BACKEND = Path(__file__).parents[2] / "backend"
PORT, DATABASE = int(sys.argv[1]), sys.argv[2]
assert DATABASE.endswith("_test")
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
os.environ.update(NO_PROXY="127.0.0.1,localhost", ENVIRONMENT="test", DATABASE_URL=f"postgresql+psycopg://shop:shop@localhost:5432/{DATABASE}", SITE_URL="http://localhost:3000", SECRET_KEY="scanner-only-secret-key-0000000000000", DATA_KEY="scanner-only-data-key-00000000000000",
                  RAZORPAY_BASE_URL="http://127.0.0.1:9900", RAZORPAY_KEY_ID="rzp_test_double", RAZORPAY_KEY_SECRET="double-key-secret", RAZORPAY_WEBHOOK_SECRET="double-hook-secret", STAFF_TWO_STEP="false", CHECK_LEAKED_PASSWORDS="false", MEDIA_DIR=f"/tmp/{DATABASE}-media")
os.makedirs(os.environ["MEDIA_DIR"], exist_ok=True)

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from tests import prepare_e2e  # noqa: E402

prepare_e2e.main()
from app.main import app  # noqa: E402
from app.security.core import limiter  # noqa: E402

limiter.hit = lambda *a, **k: None


def sign_in() -> None:
    api = f"http://127.0.0.1:{PORT}/api/v1"
    with httpx.Client(trust_env=False) as c:
        for _ in range(60):
            try:
                token = c.get(f"{api}/auth/csrf").json()["token"]
                break
            except httpx.HTTPError:
                time.sleep(0.5)
        c.post(f"{api}/auth/login", json={"email": "new-owner@example.com", "password": prepare_e2e.PASSWORD}, headers={"X-CSRF-Token": token}).raise_for_status()
        Path(sys.argv[3]).write_text("; ".join(f"{k}={v}" for k, v in c.cookies.items()) + "\n" + token + "\n")


threading.Thread(target=sign_in, daemon=True).start()
uvicorn.run(app, port=PORT, log_level="warning")
