import re
import time

import pyotp
from conftest import PASSWORD, Shopper, count
from sqlalchemy import select

from app.models import Notification, User


def mail(db, to: str, template: str) -> Notification:
    db.expire_all()
    return db.scalar(select(Notification).where(Notification.recipient == to, Notification.template == template).order_by(Notification.id.desc()))


def token_in(n: Notification) -> str:
    return re.search(r"token=([\w-]+)", n.link)[1]


def test_register_verify_login_logout(shopper, db):
    email = f"new{next(count)}@example.com"
    shopper.api("POST", "/auth/register", 201, json={"name": "New Person", "email": email, "password": PASSWORD, "accept_terms": True, "adult": True})
    u = db.scalar(select(User).where(User.email == email))
    assert u.password_hash.startswith("$argon2id$") and u.email_verified_at is None
    templates = [n.template for n in db.scalars(select(Notification).where(Notification.recipient == email))]
    n = next(n for n in db.scalars(select(Notification).where(Notification.recipient == email)) if "token=" in n.link)
    assert templates
    shopper.api("POST", "/auth/verify-email", json={"token": token_in(n)})
    db.expire_all()
    assert db.get(User, u.id).email_verified_at
    shopper.api("POST", "/auth/verify-email", 400, json={"token": token_in(n)})  # one use only
    other = Shopper()
    other.api("POST", "/auth/login", 401, json={"email": email, "password": "wrong password here"})
    other.api("POST", "/auth/login", json={"email": email.upper(), "password": PASSWORD})
    assert other.api("GET", "/auth/me")["user"]["email"] == email
    other.api("POST", "/auth/logout")
    other.api("GET", "/orders", 401)


def test_a_taken_email_cannot_be_registered_again(shopper, customer):
    """Sign-up says the email is taken, which is a deliberate trade for clarity. It is limited to 10 tries an hour per address."""
    taken = customer().email
    shopper.api("POST", "/auth/register", 409, json={"name": "Someone", "email": taken.upper(), "password": PASSWORD, "accept_terms": True, "adult": True})
    shopper.api("GET", "/orders", 401)


def test_weak_password_is_refused(shopper):
    shopper.api("POST", "/auth/register", 422, json={"name": "Someone", "email": "weak@example.com", "password": "short", "accept_terms": True, "adult": True})


def test_password_reset_signs_out_other_devices(customer, db):
    c = customer()
    other = Shopper()
    for email in (c.email, "nobody@example.com"):  # same answer either way
        other.api("POST", "/auth/forgot-password", json={"email": email})
    n = next(n for n in db.scalars(select(Notification).where(Notification.recipient == c.email).order_by(Notification.id.desc())) if "reset-password" in n.link)
    other.api("POST", "/auth/reset-password", json={"token": token_in(n), "password": "a brand new password"})
    c.api("GET", "/orders", 401)
    other.api("POST", "/auth/reset-password", 400, json={"token": token_in(n), "password": "another new password"})
    Shopper().api("POST", "/auth/login", json={"email": c.email, "password": "a brand new password"})


def test_login_is_rate_limited(shopper):
    codes = [shopper.request("POST", "/api/v1/auth/login", json={"email": "x@example.com", "password": "nope nope nope"}).status_code for _ in range(25)]
    assert codes[0] == 401 and codes[-1] == 429


def test_one_ipv6_connection_counts_as_one_visitor(shopper):
    def sign_in(address):
        return shopper.request("POST", "/api/v1/auth/login", json={"email": "x@example.com", "password": "nope nope nope"}, headers={"x-forwarded-for": address}).status_code
    codes = [sign_in(f"2001:db8:0:1::{i:x}") for i in range(1, 26)]
    assert codes[0] == 401 and codes[-1] == 429
    from starlette.requests import Request

    from app.security.core import visitor_key
    keys = [visitor_key(Request({"type": "http", "headers": [(b"x-forwarded-for", a.encode())], "client": None})) for a in ("2001:db8:0:2::1", "203.0.113.5", "::ffff:203.0.113.5", "not an address")]
    assert keys == ["2001:db8:0:2::/64", "203.0.113.5", "::ffff:203.0.113.5", "not an address"]


def test_two_factor_blocks_admin_until_code_and_rejects_replay(staff):
    s = staff()
    secret = s.api("POST", "/auth/2fa/setup", json={"password": PASSWORD})["secret"]
    code = pyotp.TOTP(secret).at(time.time() - 30)
    s.api("POST", "/auth/2fa/enable", json={"code": code, "password": PASSWORD})
    d = Shopper()
    r = d.request("POST", "/api/v1/auth/login", json={"email": s.email, "password": PASSWORD})
    d.api("GET", "/admin/dashboard", 401)
    assert "mfa" in r.text
    d.api("POST", "/auth/login", None, json={"email": s.email, "password": PASSWORD, "code": code})
    d.api("GET", "/admin/dashboard", 401)  # that step was already used
    d.api("POST", "/auth/login", json={"email": s.email, "password": PASSWORD, "code": pyotp.TOTP(secret).at(time.time() + 30)})
    d.api("GET", "/admin/dashboard")


def test_csrf_and_origin_are_enforced(customer):
    c = customer()
    token = c.headers.pop("X-CSRF-Token")
    c.api("POST", "/auth/logout", 403)
    c.headers["X-CSRF-Token"] = "0" * 32 + "." + "0" * 64
    c.api("POST", "/auth/logout", 403)
    c.headers["X-CSRF-Token"] = token
    c.api("POST", "/auth/logout", 403, headers={"Origin": "https://evil.example"})
    c.api("POST", "/auth/logout", headers={"Origin": "http://localhost:3000"})


def test_session_cookie_flags(customer, shopper):
    c = customer()
    r = shopper.request("POST", "/api/v1/auth/login", json={"email": c.email, "password": PASSWORD})
    cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith("session="))
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower()


def test_errors_are_structured_and_headers_are_set(shopper):
    r = shopper.get("/api/v1/products/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found" and r.json()["error"]["request_id"] == r.headers["x-request-id"]
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    r = shopper.post("/api/v1/auth/login", content=b"x" * (13 * 1024 * 1024))
    assert r.status_code == 413


def test_address_book_belongs_to_one_person(customer):
    from conftest import TN
    a, b = customer(), customer()
    row = a.api("POST", "/addresses", 201, json={**TN, "label": "Home"})
    b.api("PUT", f"/addresses/{row['id']}", 404, json={**TN, "label": "Mine now"})
    b.api("DELETE", f"/addresses/{row['id']}", 404)
    assert b.api("GET", "/addresses") == []
