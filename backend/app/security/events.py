"""The security log: who was refused, who failed to sign in, whose access changed. Written on its own connection, so that a request
that fails and rolls back still leaves its trace. A flood cannot fill the database, because each kind is capped per minute."""
import logging
import threading
import time
from typing import Any

from starlette.requests import Request

log = logging.getLogger("shop.security")
HIGH, WARN, INFO = "high", "warn", "info"
# Refusals worth keeping, by the error code the API answers with. Everything else is an ordinary mistake by a visitor.
REFUSALS = {"csrf_failed": INFO, "bad_origin": WARN, "rate_limited": WARN, "forbidden": WARN, "bad_signature": HIGH, "bad_token": INFO,
            "too_large": INFO, "bad_image": INFO, "bad_pdf": INFO, "not_human": WARN, "payment_mismatch": HIGH, "amount_mismatch": HIGH, "origin_only": WARN}
PER_MINUTE = 120
_seen: dict[str, tuple[int, int]] = {}
_lock = threading.Lock()


def _room(kind: str) -> bool:
    minute = int(time.time() // 60)
    with _lock:
        at, n = _seen.get(kind, (minute, 0))
        n = n + 1 if at == minute else 1
        _seen[kind] = (minute, n)
    return n <= PER_MINUTE


def record(kind: str, level: str = INFO, request: Request | None = None, user_id: int | None = None, detail: str = "", path: str = "") -> None:
    from ..db import SessionLocal
    from ..models import SecurityEvent
    from .core import client_ip, valid_ip
    state: dict[str, Any] = request.scope.get("state", {}) if request else {}
    row = {"kind": kind[:40], "level": level, "ip": valid_ip(client_ip(request)) if request else None, "user_id": user_id or state.get("user_id"),
           "path": (path or (request.url.path if request else ""))[:200], "detail": detail[:200], "request_id": state.get("request_id", "")}
    log.warning("security %s", kind, extra={"extra_fields": {"event": "security", **row}})
    if not _room(kind):
        return
    try:
        with SessionLocal() as db:
            db.add(SecurityEvent(**row))
            db.commit()
    except Exception:  # the log line above is already written, and a refusal must still reach the visitor
        log.exception("The security log could not be saved")
