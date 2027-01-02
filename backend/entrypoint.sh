#!/bin/sh
# Roles: api, worker, all (both in one container, the cheapest way to run a small store), migrate, or any other command.
set -eu
# A mounted volume belongs to root at first. Fix that once, then give root up for good.
if [ "$(id -u)" = 0 ]; then
  mkdir -p "$MEDIA_DIR"
  [ "$(stat -c %u "$MEDIA_DIR")" = 10001 ] || chown -R 10001 "$MEDIA_DIR"
  export HOME=/app
  exec setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs "$0" "$@"
fi
# Idle connections stay open longer than the web server keeps them, so the API never closes one just as the web server uses it again.
api() { exec uvicorn app.main:app --host "" --port "${PORT:-8000}" --no-server-header --no-proxy-headers --timeout-keep-alive 75 --workers "${WEB_CONCURRENCY:-1}" 2>&1; }  # one stream, so hosts do not show normal lines as errors
case "${1:-all}" in
  migrate) exec alembic upgrade head ;;
  api) api ;;
  worker) exec python -m app.workers ;;
  all)
    alembic upgrade head
    python -m app.workers & worker=$!
    (api) & web=$!
    trap 'kill -TERM $worker $web 2>/dev/null' TERM INT
    # If either one stops, stop the other too, so that the platform restarts the container instead of running half a store.
    while kill -0 $worker 2>/dev/null && kill -0 $web 2>/dev/null; do sleep 2 & wait $! || true; done
    kill -TERM $worker $web 2>/dev/null || true
    wait $web; exit $? ;;
  *) exec "$@" ;;
esac
