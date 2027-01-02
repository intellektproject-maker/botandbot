"""Hashing, tokens, sessions, CSRF, permissions and rate limits."""
import hashlib
import hmac
import ipaddress
import logging
import secrets
import threading
import time
from collections.abc import Callable
from datetime import timedelta

import httpx
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import config
from ..db import get_db
from ..errors import ApiError
from ..models import AuditLog, User, UserSession, utcnow

log = logging.getLogger("shop.security")
_hasher = PasswordHasher()  # argon2id with library defaults (RFC 9106 low-memory profile)
_DUMMY_HASH = _hasher.hash("timing-equaliser")
SECURE = config.site_url.startswith("https://")
SESSION_COOKIE = "__Host-session" if SECURE else "session"
CSRF_COOKIE = "csrf"
CART_COOKIE = "cart"

PERMISSIONS = {
    "products.manage": "Create and edit products, categories, brands and kits",
    "costs.view": "See cost prices and margins",
    "inventory.manage": "Adjust stock, warehouses, suppliers and purchase orders",
    "orders.view": "View orders",
    "orders.manage": "Change order status, approve cancellations and returns",
    "payments.view": "View payments",
    "payments.refund": "Issue refunds and record offline payments",
    "shipments.manage": "Create and update shipments",
    "customers.view": "View customers",
    "customers.manage": "Block or unblock customers",
    "invoices.manage": "Generate invoices and credit notes",
    "marketing.manage": "Coupons, promotions, campaigns and banners",
    "content.manage": "Pages, blogs, FAQs and project templates",
    "reviews.moderate": "Moderate reviews and answer questions",
    "support.manage": "Answer support tickets",
    "quotes.manage": "Prepare quotations",
    "reports.view": "Dashboard and reports",
    "ai.use": "Use AI drafting tools",
    "staff.manage": "Staff accounts and roles",
    "settings.manage": "Store settings",
    "audit.view": "Audit logs",
}
ROLES = {
    "Owner": list(PERMISSIONS),
    "Catalogue manager": ["products.manage", "content.manage", "reviews.moderate", "ai.use", "reports.view"],
    "Operations": ["orders.view", "orders.manage", "shipments.manage", "inventory.manage", "invoices.manage",
                   "customers.view", "reports.view"],
    "Finance": ["orders.view", "payments.view", "payments.refund", "invoices.manage", "costs.view", "reports.view",
                "customers.view"],
    "Support": ["orders.view", "customers.view", "support.manage", "reviews.moderate", "quotes.manage", "ai.use"],
    "Marketing": ["marketing.manage", "content.manage", "reports.view", "ai.use"],
}


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def sign(value: str, purpose: str) -> str:
    return hmac.new(config.secret_key.encode(), f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def same(a: str, b: str) -> bool:
    """Compares secrets in constant time. Unlike hmac.compare_digest it accepts any text, so a strange character is a wrong answer and not a crash."""
    return hmac.compare_digest(a.encode("utf-8", "surrogatepass"), b.encode("utf-8", "surrogatepass"))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(user: User | None, password: str) -> bool:
    """Always spends one hash so a missing account takes as long as a wrong password."""
    stored = user.password_hash if user and user.password_hash else _DUMMY_HASH
    try:
        ok = _hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False
    if ok and user and user.password_hash and _hasher.check_needs_rehash(stored):
        user.password_hash = hash_password(password)
    return ok and stored is not _DUMMY_HASH


def leaked(password: str) -> bool:
    """Is this password in a known leak? Only the first five characters of its SHA-1 leave the server, and a slow answer counts as no."""
    if not config.check_leaked_passwords:
        return False
    digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
    try:
        r = httpx.get(f"https://api.pwnedpasswords.com/range/{digest[:5]}", timeout=2, headers={"Add-Padding": "true"})
        r.raise_for_status()
    except httpx.HTTPError:
        log.info("The leaked password list did not answer")
        return False
    return any(line.partition(":")[0] == digest[5:] and line.partition(":")[2].strip() != "0" for line in r.text.splitlines())


def human(request: Request) -> None:
    """Cloudflare Turnstile. Does nothing until the store has its keys."""
    if not (config.turnstile_site_key and config.turnstile_secret_key):
        return
    token = request.headers.get("x-human-check", "")[:2048]
    ok = False
    if token:
        try:
            r = httpx.post("https://challenges.cloudflare.com/turnstile/v0/siteverify", timeout=5, data={"secret": config.turnstile_secret_key, "response": token, "remoteip": client_ip(request)})
            ok = r.status_code == 200 and r.json().get("success") is True
        except (httpx.HTTPError, ValueError):
            log.warning("Turnstile did not answer, so the request went ahead with the usual limits")
            return
    if not ok:
        raise ApiError(403, "not_human", "Please finish the check that you are a person, then try again.")


# --- request facts -------------------------------------------------------------------------------------------------
def client_ip(request: Request) -> str:
    """Take the address our own proxy appended, never the client-controlled left side of the header."""
    hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
    n = config.trusted_proxy_count
    if n and len(hops) >= n:
        return hops[-n]
    return request.client.host if request.client else "0.0.0.0"  # noqa: S104 # nosec B104 - a missing address, not a place to listen


def visitor_key(request: Request) -> str:
    """Who a limit counts. One IPv6 connection owns a whole /64 and can change its address at will, so that counts as one."""
    ip = client_ip(request)
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 4 or address.ipv4_mapped:
        return ip
    return str(ipaddress.ip_network((address, 64), strict=False))


def valid_ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


# --- rate limits ---------------------------------------------------------------------------------------------------
class Limiter:
    """Fixed window. Uses Redis when REDIS_URL is set (needed for more than one API process), memory otherwise."""

    def __init__(self) -> None:
        self._hits: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()
        self._redis = None
        if config.redis_url:
            import redis
            self._redis = redis.Redis.from_url(config.redis_url, socket_timeout=1)

    def hit(self, key: str, limit: int, seconds: int) -> None:
        if self._redis is not None:
            try:
                bucket = f"rl:{key}:{int(time.time() // seconds)}"
                pipe = self._redis.pipeline()
                pipe.incr(bucket)
                pipe.expire(bucket, seconds)
                count = pipe.execute()[0]
            except Exception:  # Redis down: keep the shop open and fall back to the in-process window
                count = self._local(key, seconds)
        else:
            count = self._local(key, seconds)
        if count > limit:
            raise ApiError(429, "rate_limited", "Too many attempts. Please wait a little and try again.",
                           headers={"Retry-After": str(seconds)})

    def _local(self, key: str, seconds: int) -> int:
        now = time.monotonic()
        with self._lock:
            count, reset = self._hits.get(key, (0, now + seconds))
            if now >= reset:
                count, reset = 0, now + seconds
            self._hits[key] = (count + 1, reset)
            if len(self._hits) > 50_000:
                self._hits = {k: v for k, v in self._hits.items() if v[1] > now}
            return count + 1

    def clear(self) -> None:
        self._hits.clear()


limiter = Limiter()


def rate_limit(name: str, limit: int, seconds: int) -> Callable:
    def dep(request: Request) -> None:
        limiter.hit(f"{name}:{visitor_key(request)}", limit, seconds)
    return dep


# --- sessions ------------------------------------------------------------------------------------------------------
def start_session(db: Session, response: Response, request: Request, user: User, mfa_passed: bool = False) -> None:
    token = new_token()
    user.last_active_at, user.erase_after = utcnow(), None
    life = timedelta(hours=config.staff_session_hours) if user.is_staff else timedelta(days=config.session_days)
    db.add(UserSession(token_hash=sha256(token), user_id=user.id, expires_at=utcnow() + life, mfa_passed=mfa_passed,
                       user_agent=request.headers.get("user-agent", "")[:255], ip=valid_ip(client_ip(request))))
    response.set_cookie(SESSION_COOKIE, token, max_age=int(life.total_seconds()), httponly=True, secure=SECURE,
                        samesite="lax", path="/")


def current_session(request: Request, db: Session = Depends(get_db)) -> UserSession | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    now = utcnow()
    s = db.scalar(select(UserSession).where(UserSession.token_hash == sha256(token)))
    if not s or s.expires_at < now or not s.user.is_active:
        return None
    if s.user.is_staff:
        quiet = now - (s.last_seen_at or s.created_at)
        if quiet > timedelta(minutes=config.staff_idle_minutes):
            return None
        if quiet > timedelta(minutes=5) or not s.last_seen_at:
            db.execute(update(UserSession).where(UserSession.id == s.id).values(last_seen_at=now))
            db.commit()
    request.state.user_id = s.user_id
    return s


def optional_user(s: UserSession | None = Depends(current_session)) -> User | None:
    return s.user if s else None


def require_user(user: User | None = Depends(optional_user)) -> User:
    if not user:
        raise ApiError(401, "sign_in_required", "Please sign in to continue.")
    return user


def require_staff(s: UserSession | None = Depends(current_session)) -> User:
    if not s:
        raise ApiError(401, "sign_in_required", "Please sign in to continue.")
    if not s.user.is_staff:
        raise ApiError(403, "forbidden", "This area is for store staff.")
    if s.user.totp_enabled and not s.mfa_passed:
        raise ApiError(401, "mfa_required", "Enter your two-factor code to continue.")
    if config.staff_two_step and not s.user.totp_enabled:
        raise ApiError(403, "two_step_needed", "Turn on two-step sign-in to open the admin.")
    return s.user


def require(*codes: str) -> Callable:
    """Staff member holding every listed permission."""
    def dep(user: User = Depends(require_staff)) -> User:
        if not set(codes) <= user.permission_codes:
            raise ApiError(403, "forbidden", "Your role does not allow this action.")
        return user
    return dep


# --- CSRF ----------------------------------------------------------------------------------------------------------
def issue_csrf(response: Response, request: Request) -> str:
    current = request.cookies.get(CSRF_COOKIE, "")
    if not csrf_valid(current):
        nonce = secrets.token_hex(16)
        current = f"{nonce}.{sign(nonce, 'csrf')}"
        response.set_cookie(CSRF_COOKIE, current, max_age=86400 * 30, secure=SECURE, samesite="lax", path="/")
    return current


def csrf_valid(value: str) -> bool:
    nonce, _, mac = value.partition(".")
    return bool(nonce) and same(mac, sign(nonce, "csrf"))


def check_csrf(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in config.origins:
        raise ApiError(403, "bad_origin", "This request came from an unexpected site.")
    cookie, header = request.cookies.get(CSRF_COOKIE, ""), request.headers.get("x-csrf-token", "")
    if not (csrf_valid(cookie) and same(cookie, header)):
        raise ApiError(403, "csrf_failed", "Your session needs a refresh. Reload the page and try again.")


# --- misc ----------------------------------------------------------------------------------------------------------
def verify_totp(user: User, code: str) -> bool:
    """Accepts each time step once, so a code seen over someone's shoulder cannot be replayed."""
    if not user.totp_secret:
        return False
    totp, step = pyotp.TOTP(user.totp_secret), int(time.time() // 30)
    for candidate in (step - 1, step, step + 1):
        if same(totp.at(candidate * 30), code.strip()) and candidate > (user.totp_last_step or 0):
            user.totp_last_step = candidate
            return True
    return False


def new_recovery_codes(user: User) -> list[str]:
    """Ten codes for a lost phone. The person sees them once, and the store keeps only fingerprints."""
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    codes = ["-".join("".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(2)) for _ in range(10)]
    user.recovery_codes = [sign(c, "recovery") for c in codes]
    return codes


def use_second_step(user: User, code: str) -> str:
    """Returns how the person proved it: app, recovery, or nothing when the code is wrong."""
    code = code.strip().upper()
    if code.isdigit():
        return "app" if verify_totp(user, code) else ""
    mark = sign(code, "recovery")
    if not any(same(mark, c) for c in user.recovery_codes):
        return ""
    user.recovery_codes = [c for c in user.recovery_codes if c != mark]
    return "recovery"


def audit(db: Session, actor: User | None, action: str, entity: str = "", entity_id: object = "",
          detail: dict | None = None, ip: str | None = None) -> None:
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity=entity, entity_id=str(entity_id),
                    detail=detail or {}, ip=ip))
