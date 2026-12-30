#!/usr/bin/env bash
# Backend for browser tests and local design work: test database, sample catalogue, and local stand-ins for
# Razorpay and Shiprocket. Nothing here talks to a real payment or courier account.
set -euo pipefail
cd "$(dirname "$0")/../backend"
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
export ENVIRONMENT=test
export DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://shop:shop@localhost:5432/shop_e2e}"
export SITE_URL="${SITE_URL:-http://localhost:3000}" SECRET_KEY=browser-tests-only-secret-key-000000000
export RAZORPAY_BASE_URL=http://127.0.0.1:9900 RAZORPAY_KEY_ID=rzp_test_double RAZORPAY_KEY_SECRET=double-key-secret RAZORPAY_WEBHOOK_SECRET=double-hook-secret
export SHIPROCKET_BASE_URL=http://127.0.0.1:9900 SHIPROCKET_EMAIL=test@example.invalid SHIPROCKET_PASSWORD=x SHIPROCKET_WEBHOOK_TOKEN=ship-token
export DATA_KEY=browser-tests-only-data-key-00000000000 STAFF_TWO_STEP=true CHECK_LEAKED_PASSWORDS=false
export MEDIA_DIR="${MEDIA_DIR:-$(mktemp -d)}"
case "$DATABASE_URL" in *_e2e*|*test*) ;; *) echo "Refusing to use a database that is not named as a test database." >&2; exit 1;; esac
PY="${PYTHON:-.venv/bin/python}"
$PY -m tests.prepare_e2e
$PY ../tests/doubles/server.py 9900 & DOUBLES=$!
trap 'kill $DOUBLES 2>/dev/null || true' EXIT
$PY -m uvicorn app.main:app --port 8000 --log-level warning ${RELOAD:+--reload}
