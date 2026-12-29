from datetime import timedelta
from typing import Annotated, Any
from urllib.parse import urlencode

import httpx
import pyotp
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from ..config import config
from ..errors import ApiError
from ..india import Gstin, Phone
from ..models import Address, AuthToken, Order, User, UserSession, utcnow
from ..security import core as sec
from ..services import carts, notify, pricing, store_settings
from .deps import CurrentUser, Db, MaybeUser

router = APIRouter(prefix="/auth", tags=["auth"])
Password = Annotated[str, StringConstraints(min_length=10, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
COMMON = {"password12", "1234567890", "qwertyuiop", "password123", "iloveyou12", "admin12345", "welcome123"}


class Register(BaseModel):
    name: Name
    email: EmailStr
    password: Password
    referral_code: str = Field("", max_length=12)
    marketing_consent: bool = False


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    code: str = Field("", max_length=6)


class TokenBody(BaseModel):
    token: str = Field(max_length=100)


class Reset(TokenBody):
    password: Password


class EmailOnly(BaseModel):
    email: EmailStr


class ChangePassword(BaseModel):
    current: str = Field("", max_length=128)
    password: Password


class Profile(BaseModel):
    name: Name
    phone: Phone | None = None
    account_type: str = Field("individual", pattern="^(individual|business)$")
    company_name: str = Field("", max_length=160)
    gstin: Gstin = ""


class Preferences(BaseModel):
    marketing: bool = False
    whatsapp: bool = False
    cart_reminders: bool = False


class Code(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


def me_json(user: User, db: Any = None) -> dict[str, Any]:
    out = {"id": user.id, "name": user.name, "email": user.email, "phone": user.phone, "email_verified": bool(user.email_verified_at), "is_staff": user.is_staff,
           "account_type": user.account_type, "company_name": user.company_name or "", "gstin": user.gstin or "", "preferences": user.preferences,
           "totp_enabled": user.totp_enabled, "referral_code": user.referral_code, "permissions": sorted(user.permission_codes), "has_password": bool(user.password_hash)}
    if db is not None:
        out["points"] = pricing.points_balance(db, user.id)
    return out


def check_password_strength(password: str, email: str) -> None:
    if password.lower() in COMMON or email.split("@")[0].lower() in password.lower() and len(password) < 14:
        raise ApiError(422, "weak_password", "That password is easy to guess. Try three or four unrelated words.", {"field": "password"})


def issue_token(db: Any, user: User, purpose: str, hours: int) -> str:
    db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None)).values(used_at=utcnow()))
    raw = sec.new_token()
    db.add(AuthToken(token_hash=sec.sha256(raw), user_id=user.id, purpose=purpose, expires_at=utcnow() + timedelta(hours=hours)))
    return raw


def use_token(db: Any, raw: str, purpose: str) -> User:
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == sec.sha256(raw), AuthToken.purpose == purpose).with_for_update())
    if not row or row.used_at or row.expires_at < utcnow():
        raise ApiError(400, "bad_token", "This link has expired or was already used. Please request a new one.")
    row.used_at = utcnow()
    return db.get(User, row.user_id)


def send_verification(db: Any, user: User) -> None:
    raw = issue_token(db, user, "verify", 48)
    notify.queue(db, key=f"verify:{sec.sha256(raw)[:16]}", channel="email", template="verify_email", recipient=user.email, user_id=user.id, subject="Confirm your email address",
                 body=f"Hi {user.name}, confirm this address to finish setting up your account. The link works for 48 hours.", link=f"{config.site_url}/verify-email?token={raw}")


def new_user(db: Any, **kw: Any) -> User:
    import secrets
    user = User(referral_code=secrets.token_hex(4).upper(), preferences={}, **kw)
    db.add(user)
    db.flush()
    return user


def link_guest_orders(db: Any, user: User) -> None:
    """Orders placed as a guest join the account only after the address is proven to belong to this person."""
    if user.email_verified_at:
        db.execute(update(Order).where(Order.user_id.is_(None), func.lower(Order.email) == user.email.lower()).values(user_id=user.id))


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"token": sec.issue_csrf(response, request)}


@router.get("/me")
def me(user: MaybeUser, db: Db) -> dict[str, Any]:
    return {"user": me_json(user, db) if user else None, "google_enabled": bool(config.google_client_id)}


@router.post("/register", status_code=201, dependencies=[Depends(sec.rate_limit("register", 10, 3600))])
def register(body: Register, request: Request, response: Response, db: Db) -> dict[str, Any]:
    check_password_strength(body.password, body.email)
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise ApiError(409, "email_taken", "An account with this email already exists. Sign in or reset your password.", {"field": "email"})
    friend = db.scalar(select(User).where(User.referral_code == body.referral_code.upper())) if body.referral_code else None
    try:
        user = new_user(db, email=email, name=body.name, password_hash=sec.hash_password(body.password), referred_by_id=friend.id if friend else None)
    except IntegrityError as e:
        raise ApiError(409, "email_taken", "An account with this email already exists.", {"field": "email"}) from e
    user.preferences = {"marketing": body.marketing_consent, "cart_reminders": body.marketing_consent, "whatsapp": False}
    send_verification(db, user)
    sec.start_session(db, response, request, user)
    carts.merge_on_login(db, request, response, user)
    db.commit()
    return me_json(user)


@router.post("/login", dependencies=[Depends(sec.rate_limit("login", 20, 900))])
def login(body: Login, request: Request, response: Response, db: Db) -> dict[str, Any]:
    email = body.email.lower()
    sec.limiter.hit(f"login-account:{email}", 10, 900)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not sec.verify_password(user, body.password) or not user.is_active:
        raise ApiError(401, "bad_credentials", "That email and password do not match.")
    mfa = False
    if user.totp_enabled:
        if not body.code:
            raise ApiError(401, "mfa_required", "Enter the 6-digit code from your authenticator app.")
        if not sec.verify_totp(user, body.code):
            db.commit()
            raise ApiError(401, "bad_code", "That code is not correct. Try the next one.")
        mfa = True
    sec.start_session(db, response, request, user, mfa)
    carts.merge_on_login(db, request, response, user)
    if user.is_staff:
        sec.audit(db, user, "staff.login", "user", user.id, ip=sec.valid_ip(sec.client_ip(request)))
    db.commit()
    return me_json(user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Db) -> dict[str, bool]:
    if token := request.cookies.get(sec.SESSION_COOKIE):
        db.execute(delete(UserSession).where(UserSession.token_hash == sec.sha256(token)))
        db.commit()
    response.delete_cookie(sec.SESSION_COOKIE, path="/", secure=sec.SECURE, httponly=True)
    return {"ok": True}


@router.post("/verify-email", dependencies=[Depends(sec.rate_limit("verify", 30, 3600))])
def verify_email(body: TokenBody, db: Db) -> dict[str, bool]:
    user = use_token(db, body.token, "verify")
    user.email_verified_at = user.email_verified_at or utcnow()
    link_guest_orders(db, user)
    db.commit()
    return {"ok": True}


@router.post("/verify-email/resend", dependencies=[Depends(sec.rate_limit("verify-resend", 5, 3600))])
def resend(user: CurrentUser, db: Db) -> dict[str, bool]:
    if not user.email_verified_at:
        send_verification(db, user)
        db.commit()
    return {"ok": True}


@router.post("/forgot-password", dependencies=[Depends(sec.rate_limit("forgot", 8, 3600))])
def forgot(body: EmailOnly, db: Db) -> dict[str, bool]:
    """Always the same answer, so this cannot be used to find out who has an account."""
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower(), User.is_active))
    if user:
        raw = issue_token(db, user, "reset", 1)
        notify.queue(db, key=f"reset:{sec.sha256(raw)[:16]}", channel="email", template="reset_password", recipient=user.email, user_id=user.id, subject="Reset your password",
                     body="Use this link within one hour to choose a new password. If you did not ask for it, you can ignore this email.", link=f"{config.site_url}/reset-password?token={raw}")
        db.commit()
    return {"ok": True}


@router.post("/reset-password", dependencies=[Depends(sec.rate_limit("reset", 10, 3600))])
def reset(body: Reset, db: Db) -> dict[str, bool]:
    user = use_token(db, body.token, "reset")
    check_password_strength(body.password, user.email)
    user.password_hash = sec.hash_password(body.password)
    user.email_verified_at = user.email_verified_at or utcnow()
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))  # sign out everywhere
    db.commit()
    return {"ok": True}


@router.post("/change-password", dependencies=[Depends(sec.rate_limit("change-password", 10, 3600))])
def change_password(body: ChangePassword, request: Request, user: CurrentUser, db: Db) -> dict[str, bool]:
    if user.password_hash and not sec.verify_password(user, body.current):
        raise ApiError(422, "bad_credentials", "Your current password is not correct.", {"field": "current"})
    check_password_strength(body.password, user.email)
    user = db.get(User, user.id)
    user.password_hash = sec.hash_password(body.password)
    keep = sec.sha256(request.cookies.get(sec.SESSION_COOKIE, ""))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.token_hash != keep))
    db.commit()
    return {"ok": True}


@router.put("/profile")
def profile(body: Profile, user: CurrentUser, db: Db) -> dict[str, Any]:
    user = db.get(User, user.id)
    for k, v in body.model_dump().items():
        setattr(user, k, v)
    db.commit()
    return me_json(user)


@router.put("/preferences")
def preferences(body: Preferences, user: CurrentUser, db: Db) -> dict[str, Any]:
    user = db.get(User, user.id)
    user.preferences = body.model_dump()
    db.commit()
    return user.preferences


@router.get("/sessions")
def sessions(request: Request, user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    mine = sec.sha256(request.cookies.get(sec.SESSION_COOKIE, ""))
    return [{"id": s.id, "device": s.user_agent, "ip": str(s.ip or ""), "since": s.created_at, "current": s.token_hash == mine}
            for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at > utcnow()).order_by(UserSession.id.desc()))]


@router.delete("/sessions/{session_id}")
def end_session(session_id: int, user: CurrentUser, db: Db) -> dict[str, bool]:
    db.execute(delete(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id))
    db.commit()
    return {"ok": True}


# --- two-factor ----------------------------------------------------------------------------------------------------
@router.post("/2fa/setup")
def totp_setup(user: CurrentUser, db: Db) -> dict[str, str]:
    user = db.get(User, user.id)
    if user.totp_enabled:
        raise ApiError(409, "already_enabled", "Two-factor sign-in is already on.")
    user.totp_secret = pyotp.random_base32()
    db.commit()
    return {"secret": user.totp_secret, "uri": pyotp.TOTP(user.totp_secret).provisioning_uri(name=user.email, issuer_name=store_settings.get(db, "branding")["name"])}


@router.post("/2fa/enable", dependencies=[Depends(sec.rate_limit("totp", 10, 600))])
def totp_enable(body: Code, request: Request, user: CurrentUser, db: Db) -> dict[str, bool]:
    user = db.get(User, user.id)
    if user.totp_enabled or not sec.verify_totp(user, body.code):
        raise ApiError(422, "bad_code", "That code is not correct. Check your phone's clock and try the next one.", {"field": "code"})
    user.totp_enabled = True
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.token_hash != sec.sha256(request.cookies.get(sec.SESSION_COOKIE, ""))))
    db.execute(update(UserSession).where(UserSession.user_id == user.id).values(mfa_passed=True))
    sec.audit(db, user, "2fa.enabled", "user", user.id)
    db.commit()
    return {"ok": True}


@router.post("/2fa/disable", dependencies=[Depends(sec.rate_limit("totp", 10, 600))])
def totp_disable(body: Code, user: CurrentUser, db: Db) -> dict[str, bool]:
    user = db.get(User, user.id)
    if not sec.verify_totp(user, body.code):
        db.commit()
        raise ApiError(422, "bad_code", "That code is not correct.", {"field": "code"})
    user.totp_enabled, user.totp_secret = False, None
    sec.audit(db, user, "2fa.disabled", "user", user.id)
    db.commit()
    return {"ok": True}


# --- Google (optional) ---------------------------------------------------------------------------------------------
@router.get("/google/start", dependencies=[Depends(sec.rate_limit("google", 20, 900))])
def google_start() -> RedirectResponse:
    if not config.google_client_id:
        raise ApiError(503, "not_configured", "Google sign-in is not available.")
    state = sec.new_token()
    r = RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": config.google_client_id, "redirect_uri": f"{config.site_url}/api/v1/auth/google/callback", "response_type": "code", "scope": "openid email profile", "state": state}))
    r.set_cookie("oauth_state", sec.sha256(state), max_age=600, httponly=True, secure=sec.SECURE, samesite="lax", path="/api/v1/auth/google")
    return r


@router.get("/google/callback")
def google_callback(request: Request, db: Db, code: str = "", state: str = "") -> RedirectResponse:
    import hmac
    back = RedirectResponse(f"{config.site_url}/login?error=google", status_code=303)
    back.delete_cookie("oauth_state", path="/api/v1/auth/google")
    if not code or not state or not hmac.compare_digest(sec.sha256(state), request.cookies.get("oauth_state", "")):
        return back
    try:
        tok = httpx.post("https://oauth2.googleapis.com/token", timeout=10, data={
            "code": code, "client_id": config.google_client_id, "client_secret": config.google_client_secret, "grant_type": "authorization_code",
            "redirect_uri": f"{config.site_url}/api/v1/auth/google/callback"})
        tok.raise_for_status()
        info = httpx.get("https://openidconnect.googleapis.com/v1/userinfo", timeout=10, headers={"Authorization": f"Bearer {tok.json()['access_token']}"})
        info.raise_for_status()
        who = info.json()
    except (httpx.HTTPError, KeyError, ValueError):
        return back
    if not who.get("email_verified") or not who.get("sub"):
        return back
    user = db.scalar(select(User).where(User.google_sub == who["sub"])) or db.scalar(select(User).where(func.lower(User.email) == who["email"].lower()))
    if user and user.totp_enabled:  # staff with 2FA use the password form, where the code is checked
        return RedirectResponse(f"{config.site_url}/login?error=use_password", status_code=303)
    if user and not user.google_sub:
        if not user.email_verified_at:  # someone else may have registered this address first: drop their access
            user.password_hash = None
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        user.google_sub = who["sub"]
    if not user:
        user = new_user(db, email=who["email"].lower(), name=(who.get("name") or "Customer")[:120], google_sub=who["sub"])
    if not user.is_active:
        return back
    user.email_verified_at = user.email_verified_at or utcnow()
    link_guest_orders(db, user)
    ok = RedirectResponse(f"{config.site_url}/account", status_code=303)
    ok.delete_cookie("oauth_state", path="/api/v1/auth/google")
    sec.start_session(db, ok, request, user)
    carts.merge_on_login(db, request, ok, user)
    db.commit()
    return ok


# --- address book --------------------------------------------------------------------------------------------------
def address_json(a: Address) -> dict[str, Any]:
    return {k: getattr(a, k) for k in ("id", "label", "name", "phone", "line1", "line2", "city", "state_code", "pincode", "is_default")}
