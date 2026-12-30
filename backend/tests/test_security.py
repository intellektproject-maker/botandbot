"""Attacks on our own store. Each test plays someone who should not get what they ask for. The full list is in docs/security.md."""
import gzip
import io
import json
import re
import time
import zipfile
from datetime import timedelta

import pyotp
import pytest
from conftest import PASSWORD, TN, Shopper, count, doubles, get_order
from fastapi.routing import APIRoute
from PIL import Image
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.config import Config, config
from app.db import SessionLocal, engine
from app.errors import ApiError
from app.main import app
from app.models import (
    Address,
    AuditLog,
    Consent,
    Invoice,
    Notification,
    Order,
    Product,
    SecurityEvent,
    SupportTicket,
    User,
    UserSession,
    utcnow,
)
from app.security import core as sec
from app.security import vault
from app.security.core import PERMISSIONS, ROLES
from app.services import privacy, store_settings
from app.workers import jobs


def routes():
    for r in app.routes:
        if type(r).__name__ == "_IncludedRouter":
            yield from r.effective_route_contexts()
        elif isinstance(r, APIRoute):
            yield r


def guards(dependant) -> set[str]:
    """The permissions that a route asks for, read from the route itself."""
    out: set[str] = set()
    for d in dependant.dependencies:
        if getattr(d.call, "__qualname__", "").startswith("require.<"):
            out |= {x for c in d.call.__closure__ or [] for x in ([c.cell_contents] if isinstance(c.cell_contents, str) else c.cell_contents if isinstance(c.cell_contents, tuple) else []) if x in PERMISSIONS}
        out |= guards(d)
    return out


ADMIN = [(m, re.sub(r"\{[^}]+\}", "1", r.path), guards(r.dependant)) for r in routes() if "/admin" in r.path for m in sorted(r.methods - {"HEAD"})]
MINE = {"/api/v1/auth/", "/api/v1/account", "/api/v1/privacy", "/api/v1/addresses"}


# --- 3 and 4: roles and ownership ------------------------------------------------------------------------------------
@pytest.mark.parametrize("role", list(ROLES))
def test_each_role_is_refused_everything_outside_its_powers(staff, role):
    s, tried = staff(role), 0
    for method, path, needs in ADMIN:
        if needs and not needs & set(ROLES[role]):
            r = s.request(method, path, json={})
            assert r.status_code == 403, f"{role} got {r.status_code} from {method} {path}"
            tried += 1
    assert tried > 25 or role == "Owner"


def test_every_admin_route_names_a_permission_or_checks_inside(customer):
    inside = {"/r", "/r/1", "/r/1/1", "/r/1/meta", "/pictures", "/pictures/1", "/uploads/1", "/products"}  # these look at the role in their own code, tested below
    any_staff = {"/setup", "/refs/1", "/variants"}  # names for pickers and the launch list, without customer data or costs
    open_to_staff = {p.removeprefix("/api/v1/admin") for _, p, needs in ADMIN if not needs}
    assert open_to_staff <= inside | any_staff, open_to_staff - inside - any_staff
    c = customer()
    for who, code in ((Shopper(), 401), (c, 403)):
        for method, path, _ in ADMIN:
            assert who.request(method, path, json={}).status_code == code, f"{method} {path}"


@pytest.mark.parametrize("role", ["Catalogue manager", "Support", "Marketing", "Finance", "Operations"])
def test_lists_and_uploads_follow_the_role_too(staff, role):
    s = staff(role)
    mine = {r["name"]: r for r in s.api("GET", "/admin/r")} if isinstance(s.api("GET", "/admin/r"), list) else {}
    for name in ("coupons", "categories", "pages", "tax-classes", "suppliers", "warehouses", "shipping-rules"):
        for method, path in (("GET", f"/admin/r/{name}"), ("POST", f"/admin/r/{name}"), ("DELETE", f"/admin/r/{name}/1")):
            r = s.request(method, f"/api/v1{path}", json={})
            if r.status_code < 400:
                assert not mine or name in mine, f"{role} may not {method} {path}"
    for name, perm in (("tax-classes", "settings.manage"), ("suppliers", "inventory.manage"), ("coupons", "marketing.manage")):
        if perm not in ROLES[role]:
            assert s.request("POST", f"/api/v1/admin/r/{name}", json={"name": "x"}).status_code == 403
    if not {"products.manage", "content.manage", "marketing.manage", "settings.manage"} & set(ROLES[role]):
        assert s.request("POST", "/api/v1/admin/uploads/image", files={"file": ("a.png", picture())}).status_code == 403
    if not {"products.manage", "inventory.manage", "quotes.manage"} & set(ROLES[role]):
        s.api("GET", "/admin/products", 403)


def test_nobody_reaches_another_customers_things(customer, product, db):
    a, b = customer(), customer()
    o = a.buy(product())
    address = a.api("POST", "/addresses", 201, json=TN)
    ticket = a.api("POST", "/support/tickets", 201, json={"name": "Asha", "email": a.email, "subject": "Private", "message": "My private message here."})
    tid = db.scalar(select(SupportTicket.id).where(SupportTicket.number == ticket["number"]))
    session = a.api("GET", "/auth/sessions")[0]["id"]
    project = a.api("POST", "/projects/saved", None, json={"name": "Mine", "inputs": {}, "items": []})
    n = o["order_number"]
    for who in (b, Shopper()):
        for method, path, body in (("GET", f"/orders/{n}", None), ("GET", f"/orders/{n}/invoice", None), ("POST", f"/orders/{n}/cancel", {"reason": "not mine at all"}), ("POST", f"/orders/{n}/returns", {"reason": "faulty item", "items": [{"order_item_id": 1, "qty": 1}]}),
                                   ("POST", f"/orders/{n}/reorder", {}), ("POST", f"/payments/{n}/retry", {}), ("PUT", f"/addresses/{address['id']}", {**TN, "name": "Taken over"}), ("DELETE", f"/addresses/{address['id']}", None),
                                   ("POST", f"/support/tickets/{tid}/reply", {"message": "I am reading your ticket"}), ("GET", f"/projects/saved/{project.get('id', 1)}", None), ("DELETE", f"/projects/saved/{project.get('id', 1)}", None)):
            r = who.request(method, f"/api/v1{path}", json=body)
            assert r.status_code in (401, 403, 404, 405) or (method == "DELETE" and r.status_code < 300), f"{method} {path}: {r.status_code}"
            assert "9876543210" not in r.text and "12 Test Street" not in r.text and "private message" not in r.text
    b.api("DELETE", f"/auth/sessions/{session}", None)
    assert a.api("GET", "/auth/me")["user"], "someone else ended this session"
    db.expire_all()
    assert db.scalar(select(Address.name).where(Address.id == address["id"])) == "Asha Test"
    assert get_order(db, o).status == "confirmed"


def test_an_order_link_cannot_be_guessed(shopper, product):
    o = shopper.buy(product())
    wrong = [Shopper().request("GET", f"/api/v1/orders/{o['order_number']}", headers={"X-Order-Token": f"guess-{i}"}).status_code for i in range(40)]
    assert set(wrong) <= {404, 401, 403, 429} and 429 in wrong


def test_extra_fields_cannot_raise_anyones_powers(shopper, customer, db):
    email = f"mass{next(count)}@example.com"
    shopper.api("POST", "/auth/register", 201, json={"name": "Sneaky", "email": email, "password": PASSWORD, "accept_terms": True, "adult": True, "is_staff": True, "roles": ["Owner"], "email_verified_at": "2020-01-01T00:00:00Z", "id": 1})
    c = customer()
    c.api("PUT", "/auth/profile", json={"name": "Sneaky", "is_staff": True, "is_active": True, "totp_enabled": True, "email": "owner@example.com"})
    for u in (db.scalar(select(User).where(User.email == email)), db.get(User, c.user_id)):
        assert not u.is_staff and not u.roles and u.email.startswith(("mass", "user")) and not u.totp_enabled
    assert db.scalar(select(User.email_verified_at).where(User.email == email)) is None


# --- 5 and 6: hostile input ------------------------------------------------------------------------------------------
SQL = ["' OR '1'='1", "1; DROP TABLE users;--", "' UNION SELECT password_hash FROM users--", "\\' OR 1=1--", "%' AND pg_sleep(3)--", "$$; SELECT pg_sleep(3)", "\x00", "{{7*7}}", "${7*7}", "'\"<script>alert(1)</script>"]


@pytest.mark.parametrize("bad", SQL)
def test_injection_is_only_text(shopper, staff, bad, db):
    before, started = db.scalar(select(func.count()).select_from(User)), time.monotonic()
    s = staff()
    for who, path, name in ((shopper, "/products", "q"), (shopper, "/products", "sort"), (shopper, "/products", "brand"), (shopper, "/products", "origin"), (shopper, "/search/suggest", "q"), (s, "/admin/orders", "q"), (s, "/admin/customers", "q"), (s, "/admin/products", "q"), (s, "/admin/audit-logs", "q")):
        r = who.request("GET", f"/api/v1{path}", params={name: bad})
        assert r.status_code in (200, 404, 422), f"{path} {name}: {r.status_code} {r.text[:200]}"
        assert "argon2" not in r.text and "psycopg" not in r.text and "Traceback" not in r.text
    r = shopper.request("POST", "/api/v1/auth/login", json={"email": "a@example.com", "password": bad})
    assert r.status_code == 401
    assert time.monotonic() - started < 3 and db.scalar(select(func.count()).select_from(User)) >= before


def test_scripts_are_removed_from_what_staff_publish(staff, shopper, db):
    s = staff()
    page = s.api("POST", "/admin/r/pages", None, json={"slug": f"xss-{next(count)}", "title": "Safe", "is_published": True,
                 "body": '<p onclick="x()">Hi</p><script>alert(1)</script><img src=x onerror=alert(1)><a href="javascript:alert(1)">a</a><iframe src="https://evil.example"></iframe><svg onload=alert(1)>'})
    out = shopper.api("GET", f"/pages/{page['slug']}")["body"]
    assert "Hi" in out and not re.search(r"<script|onerror|onclick|onload|javascript:|<iframe|<svg", out, re.I), out


def test_what_shoppers_write_stays_text(shopper, staff, db):
    r = shopper.api("POST", "/support/tickets", 201, json={"name": "<b>Eve</b>", "email": "eve@example.com", "subject": "<script>alert(1)</script>", "message": "<img src=x onerror=alert(1)> hello there"})
    from app.services import notify
    for n in db.scalars(select(Notification).where(Notification.subject.contains(r["number"]))):
        html = notify.render_email(db, n)
        assert "<script>alert" not in html and "<img src=x" not in html


def picture(fmt: str = "PNG", size=(40, 40)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "red").save(out, fmt)
    return out.getvalue()


def test_uploads_are_checked_and_rebuilt(staff):
    s = staff()
    hidden = picture() + b"<?php system($_GET['c']); ?><script>alert(1)</script>"
    ok = s.request("POST", "/api/v1/admin/uploads/image", files={"file": ("../../etc/passwd.php", hidden, "image/png")})
    assert ok.status_code in (200, 201), ok.text
    url = ok.json()["url"]
    assert ".." not in url and ".php" not in url and "passwd" not in url
    saved = s.get(url.replace("http://localhost:3000", ""))
    if saved.status_code == 200:
        assert b"<?php" not in saved.content and b"<script>" not in saved.content
    for name, data in (("a.svg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'), ("a.png", b"MZ" + b"0" * 400), ("a.html", b"<script>alert(1)</script>"), ("a.png", b""), ("a.gif", b"GIF89a" + b"\x00" * 20)):
        assert s.request("POST", "/api/v1/admin/uploads/image", files={"file": (name, data, "image/png")}).status_code in (413, 415, 422), name


@pytest.mark.parametrize("inside", [b"/S /JavaScript /JS (app.alert(1))", b"/S /Launch /F (cmd.exe)", b"/EmbeddedFiles", b"/Encrypt 1 0 R"])
def test_active_pdf_files_are_refused(inside):
    from app.integrations import storage
    with pytest.raises(ApiError):
        storage.refuse_active_pdf(b"%PDF-1.7\n1 0 obj<<" + inside + b">>endobj\n%%EOF")


def test_a_workbook_that_unpacks_to_fill_the_memory_is_refused(staff):
    s, out = staff(), io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (130 * 1024 * 1024))
    r = s.request("POST", "/api/v1/admin/products/import", files={"file": ("bomb.xlsx", out.getvalue())}, params={"apply": "false"})
    assert r.status_code == 413, r.text


def test_the_server_never_fetches_an_address_a_visitor_gives(shopper, staff, monkeypatch):
    """There is no 'import from a web address' in the store. This proves that addresses in ordinary fields are not opened."""
    import httpx
    seen: list[str] = []
    real = httpx.Client.send
    monkeypatch.setattr(httpx.Client, "send", lambda self, r, **k: (seen.append(str(r.url)), real(self, r, **k))[1] if "localhost:3000" in str(r.url) else seen.append(str(r.url)))
    bad = "http://169.254.169.254/latest/meta-data/"
    shopper.request("POST", "/api/v1/support/tickets", json={"name": "Eve", "email": "eve@example.com", "subject": bad, "message": bad})
    s = staff()
    s.request("PUT", "/api/v1/admin/settings/home", json={"about_image": bad})
    s.request("POST", "/api/v1/admin/r/brands", json={"name": f"B{next(count)}", "slug": f"b{next(count)}", "logo_url": bad})
    assert not [u for u in seen if "169.254" in u]


def test_oversized_and_broken_requests(shopper):
    assert shopper.request("POST", "/api/v1/auth/login", content=b"[" * 200_000, headers={"Content-Type": "application/json"}).status_code in (400, 413, 422)
    assert shopper.request("POST", "/api/v1/cart/items", content=b"\xff\xfe", headers={"Content-Type": "application/json"}).status_code in (400, 422)
    assert shopper.request("POST", "/api/v1/cart/items", content=b"0" * (config.max_request_mb * 1024 * 1024 + 10)).status_code == 413
    for qty in (-1, 0, 10**9, "1e9", None, 1.5):
        assert shopper.request("POST", "/api/v1/cart/items", json={"variant_id": 1, "qty": qty}).status_code in (404, 409, 422)


def test_prices_from_the_browser_are_ignored(shopper, product, db):
    v = product(price=1000)
    shopper.request("POST", "/api/v1/cart/items", json={"variant_id": v.id, "qty": 1, "price": 1, "unit_price": 1})
    o = shopper.checkout(grand_total=1, total=1, discount=999, shipping_charge=-500)
    assert get_order(db, o).grand_total >= 1000 and doubles.state.orders[o["payment"]["razorpay_order_id"]]["amount"] >= 100000


# --- 2: accounts -----------------------------------------------------------------------------------------------------
def turn_on(s: Shopper) -> tuple[str, list[str]]:
    secret = s.api("POST", "/auth/2fa/setup", json={"password": PASSWORD})["secret"]
    return secret, s.api("POST", "/auth/2fa/enable", json={"code": pyotp.TOTP(secret).at(time.time() - 30)})["recovery_codes"]


def test_staff_cannot_open_the_admin_without_two_steps(staff, customer, monkeypatch):
    monkeypatch.setattr(config, "staff_two_step", True)
    s = staff()
    assert s.api("GET", "/auth/me")["user"]["two_step_needed"]
    for method, path, _ in ADMIN[::7]:
        r = s.request(method, path, json={})
        assert r.status_code == 403 and r.json()["error"]["code"] == "two_step_needed", path
    s.api("POST", "/auth/2fa/setup", 422, json={"password": "not the password"})
    turn_on(s)
    s.api("GET", "/admin/dashboard")
    assert customer().api("GET", "/auth/me")["user"]["two_step_needed"] is False


def test_a_recovery_code_works_once(staff, db):
    s = staff()
    _, codes = turn_on(s)
    assert len(codes) == 10 == len(set(codes))
    u = db.get(User, s.user_id)
    assert not any(c in json.dumps(u.recovery_codes) for c in codes)  # only their hashes are stored
    d = Shopper()
    d.api("POST", "/auth/login", json={"email": s.email, "password": PASSWORD, "code": codes[0].upper()})
    d.api("GET", "/admin/dashboard")
    Shopper().api("POST", "/auth/login", 401, json={"email": s.email, "password": PASSWORD, "code": codes[0]})
    assert db.scalar(select(func.count()).select_from(Notification).where(Notification.recipient == s.email, Notification.subject.contains("recovery code")))


def test_the_two_step_code_cannot_be_guessed(staff):
    s = staff()
    turn_on(s)
    d = Shopper()
    got = [d.request("POST", "/api/v1/auth/login", json={"email": s.email, "password": PASSWORD, "code": f"{i:06d}"}).status_code for i in range(14)]
    assert 200 not in got and got[-1] == 429


def test_an_idle_staff_session_ends(staff, customer, db):
    s, c = staff(), customer()
    db.execute(UserSession.__table__.update().where(UserSession.user_id.in_([s.user_id, c.user_id])).values(last_seen_at=utcnow() - timedelta(minutes=config.staff_idle_minutes + 1), created_at=utcnow() - timedelta(hours=5)))
    db.commit()
    s.api("GET", "/admin/dashboard", 401)
    c.api("GET", "/orders")  # a shopper stays signed in


def test_changing_the_email_needs_the_password_and_the_new_inbox(customer, db):
    c, new = customer(), f"moved{next(count)}@example.com"
    c.api("POST", "/auth/email", 422, json={"email": new, "password": "wrong password"})
    c.api("POST", "/auth/email", json={"email": new, "password": PASSWORD})
    assert c.api("GET", "/auth/me")["user"]["email"] == c.email
    link = db.scalar(select(Notification).where(Notification.recipient == new)).link
    token = link.split("token=")[1]
    c.api("POST", "/auth/verify-email", 400, json={"token": token})  # a token works only for its own purpose
    Shopper().api("POST", "/auth/email/confirm", json={"token": token})
    assert c.api("GET", "/auth/me")["user"]["email"] == new
    assert db.scalar(select(Notification).where(Notification.recipient == c.email, Notification.subject.contains("email of your account")))
    taken = customer().email
    c.api("POST", "/auth/email", json={"email": taken, "password": PASSWORD})  # does not say that it is taken
    assert not db.scalar(select(Notification).where(Notification.recipient == taken, Notification.template == "verify_email"))


def test_reset_links_expire_and_are_forgotten_after_sending(customer, db, monkeypatch):
    c = customer()
    Shopper().api("POST", "/auth/forgot-password", json={"email": c.email})
    n = db.scalar(select(Notification).where(Notification.recipient == c.email, Notification.template == "reset_password"))
    token = n.link.split("token=")[1]
    with engine.connect() as raw:
        assert token not in raw.scalar(text("SELECT link FROM notifications WHERE id = :i"), {"i": n.id})
    db.execute(text("UPDATE auth_tokens SET expires_at = now() - interval '1 minute' WHERE user_id = :u"), {"u": c.user_id})
    db.commit()
    Shopper().api("POST", "/auth/reset-password", 400, json={"token": token, "password": "a brand new long one"})


def test_phone_codes(customer, db, monkeypatch):
    c = customer()
    c.api("POST", "/auth/phone/send", 503, json={"phone": "9876500001"})
    for k, v in (("whatsapp_token", "t"), ("whatsapp_phone_number_id", "1"), ("whatsapp_code_template", "code")):
        monkeypatch.setattr(config, k, v)
    c.api("POST", "/auth/phone/send", json={"phone": "9876500001"})
    code = db.scalar(select(Notification).where(Notification.user_id == c.user_id, Notification.template == "phone_code")).link
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    c.api("POST", "/auth/phone/confirm", 422, json={"code": wrong})
    me = c.api("POST", "/auth/phone/confirm", json={"code": code})
    assert me["phone_verified"] and me["phone"].endswith("9876500001")
    c.api("POST", "/auth/phone/confirm", 422, json={"code": code})
    c.api("POST", "/auth/phone/send", json={"phone": "9876500002"})
    db.expire_all()
    right = db.scalars(select(Notification).where(Notification.user_id == c.user_id, Notification.template == "phone_code").order_by(Notification.id.desc())).first().link
    for i in range(5):
        c.api("POST", "/auth/phone/confirm", 422, json={"code": f"{(int(right) + 7 + i) % 1_000_000:06d}"})
    c.api("POST", "/auth/phone/confirm", 422, json={"code": right})  # five wrong guesses kill the code


def test_leaked_passwords_are_refused(shopper, monkeypatch):
    import hashlib

    import httpx
    monkeypatch.setattr(config, "check_leaked_passwords", True)
    asked = []

    def answer(url, **_):
        asked.append(url)
        return httpx.Response(200, text=hashlib.sha1(b"three unrelated words", usedforsecurity=False).hexdigest().upper()[5:] + ":42\r\n" + "0" * 35 + ":0", request=httpx.Request("GET", url))
    monkeypatch.setattr(sec.httpx, "get", answer)
    body = {"name": "Leaky", "email": f"leak{next(count)}@example.com", "accept_terms": True, "adult": True}
    r = shopper.request("POST", "/api/v1/auth/register", json={**body, "password": "three unrelated words"})
    assert r.json()["error"]["code"] == "leaked_password" and len(asked[0].rsplit("/", 1)[1]) == 5  # five characters are all that leaves
    shopper.api("POST", "/auth/register", 201, json={**body, "password": "another fine sentence"})


def test_the_visitor_check_guards_the_public_forms(shopper, monkeypatch):
    import httpx
    monkeypatch.setattr(config, "turnstile_site_key", "site")
    monkeypatch.setattr(config, "turnstile_secret_key", "secret")
    monkeypatch.setattr(sec.httpx, "post", lambda url, data, **_: httpx.Response(200, json={"success": data["response"] == "good"}, request=httpx.Request("POST", url)))
    form = {"email": "nobody@example.com"}
    shopper.api("POST", "/auth/forgot-password", 403, json=form)
    shopper.api("POST", "/auth/forgot-password", 403, json=form, headers={"X-Human-Check": "bad"})
    shopper.api("POST", "/auth/forgot-password", json=form, headers={"X-Human-Check": "good"})
    assert shopper.api("GET", "/auth/me")["human_check"] == "site"


# --- 7: limits -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("path", "body", "most"), [("/auth/register", {}, 12), ("/auth/forgot-password", {"email": "x@example.com"}, 10), ("/support/tickets", {"name": "Eve", "email": "e@example.com", "subject": "Hello there", "message": "Hello there again"}, 8),
                                                    ("/newsletter", {"email": "x@example.com"}, 7), ("/orders/track", {"order_number": "BB-1", "contact": "x@example.com"}, 45), ("/checkout", {}, 45), ("/ai/chat", {"message": "hello"}, 45), ("/quotations", {"name": "Eve"}, 12)])
def test_sensitive_forms_have_limits(shopper, path, body, most):
    got = [shopper.request("POST", f"/api/v1{path}", json=body, headers={"Idempotency-Key": f"limit-{i:08d}"}).status_code for i in range(most)]
    assert 429 in got, f"{path}: {got}"


def test_coupon_codes_cannot_be_guessed(shopper):
    assert 429 in [shopper.request("PUT", "/api/v1/cart/coupon", json={"code": f"GUESS{i}"}).status_code for i in range(32)]


def test_every_public_write_has_a_limit():
    """Reads the routes, so a new public form without a limit fails here."""
    def limited(d) -> bool:
        return any(getattr(x.call, "__qualname__", "").startswith("rate_limit") or limited(x) for x in d.dependencies)
    free = [f"{m} {r.path}" for r in routes() for m in r.methods - {"HEAD", "GET"} if "/admin" not in r.path and not limited(r.dependant)]
    harmless = {"/auth/logout", "/auth/preferences", "/auth/sessions/{session_id}", "/wishlist/{product_id}", "/addresses/{address_id}", "/notifications/read", "/cart", "/cart/items/{item_id}", "/cart/coupon", "/projects/saved/{project_id}", "/payments/webhook", "/webhooks/razorpay", "/webhooks/shipping", "/ai/saved-projects/{project_id}"}
    left = [f for f in free if not any(f.endswith(h) for h in harmless)]
    assert not left, left


# --- 10: encryption at rest ------------------------------------------------------------------------------------------
def test_personal_details_are_unreadable_in_the_database(customer, product, db, staff):
    c = customer()
    c.api("PUT", "/auth/profile", json={"name": "Asha Test", "phone": "9123456780"})
    c.api("POST", "/addresses", 201, json=TN)
    o = c.buy(product())
    with engine.connect() as raw:
        for table in vault.SEALED:
            for row in raw.execute(text(f"SELECT t::text AS all FROM {table} t")):  # noqa: S608
                assert "9876543210" not in row.all and "9123456780" not in row.all and "12 Test Street" not in row.all, table
        assert raw.scalar(text("SELECT phone FROM users WHERE id = :i"), {"i": c.user_id}).startswith(vault.MARK)
    assert get_order(db, o).shipping_address["line1"] == "12 Test Street"
    s = staff()
    assert [x["number"] for x in s.api("GET", "/admin/orders", params={"q": "98765 43210"})["items"]].count(o["order_number"]) == 1
    assert any(x["email"] == c.email for x in s.api("GET", "/admin/customers", params={"q": "9123456780"})["items"])
    assert not s.api("GET", "/admin/customers", params={"q": "91234"})["items"]  # part of a number finds nothing


def test_private_files_are_encrypted_on_disk():
    from app.integrations import storage
    key = storage._put("purchase-orders/test.pdf", b"%PDF-1.7 secret offer", "application/pdf", private=True)
    path = next((storage.ROOT / "private").rglob("test.pdf"))
    assert b"secret offer" not in path.read_bytes() and storage.read_private(key) == b"%PDF-1.7 secret offer"
    storage.delete_private(key)
    assert not path.exists()


def test_the_key_can_be_replaced(monkeypatch, customer):
    c = customer()
    c.api("PUT", "/auth/profile", json={"name": "Asha Test", "phone": "9123456781"})
    old = config.data_key
    monkeypatch.setattr(config, "data_key", f"the-new-key-that-is-also-long-enough-000,{old}")
    vault._keys.cache_clear()
    try:
        with engine.begin() as raw:
            assert vault.reseal(raw) > 0
        monkeypatch.setattr(config, "data_key", "the-new-key-that-is-also-long-enough-000")
        vault._keys.cache_clear()
        with SessionLocal() as d:
            assert d.get(User, c.user_id).phone.endswith("9123456781")
        monkeypatch.setattr(config, "data_key", f"{old},the-new-key-that-is-also-long-enough-000")
        vault._keys.cache_clear()
        with engine.begin() as raw:
            vault.reseal(raw)
    finally:
        monkeypatch.setattr(config, "data_key", old)
        vault._keys.cache_clear()
    with SessionLocal() as d:
        assert d.get(User, c.user_id).phone.endswith("9123456781")


def test_production_refuses_unsafe_settings():
    good = dict(environment="production", site_url="https://shop.example.in", secret_key="a" * 40, data_key="b" * 40, database_url="postgresql+psycopg://a:b@db/shop")
    for bad in ({"data_key": ""}, {"data_key": "a" * 40}, {"secret_key": "change-me"}, {"staff_two_step": False}, {"site_url": "http://shop.example.in"}):
        with pytest.raises(ValueError):
            Config(_env_file=None, **{**good, **bad})


# --- 12: the security log --------------------------------------------------------------------------------------------
def test_attacks_leave_a_trace_and_reach_the_owner(shopper, staff, customer, db):
    s = staff()
    since = utcnow()
    Shopper().request("POST", "/api/v1/auth/login", json={"email": s.email, "password": "wrong"})
    customer().api("GET", "/admin/dashboard", 403)
    doubles_hook = shopper.request("POST", "/api/v1/webhooks/razorpay", content=b"{}", headers={"X-Razorpay-Signature": "0" * 64})
    assert doubles_hook.status_code in (400, 401, 403)
    kinds = {e.kind for e in db.scalars(select(SecurityEvent).where(SecurityEvent.created_at >= since))}
    assert {"sign_in_failed", "forbidden", "bad_signature"} <= kinds, kinds
    s.api("POST", "/admin/staff", 201, json={"name": "New Person", "email": f"new-staff{next(count)}@example.com", "role_ids": [db.scalar(text("SELECT id FROM roles WHERE name = 'Support'"))]})
    jobs.security_watch()
    assert db.scalar(select(Notification).where(Notification.template == "staff_alert", Notification.subject.contains("staff added"), Notification.created_at >= since))
    page = s.api("GET", "/admin/security")
    assert page["items"] and len(page["controls"]) == 5
    staff("Support").api("GET", "/admin/security", 403)


def test_secrets_stay_out_of_answers_and_logs(shopper, caplog, customer):
    c = customer()
    with caplog.at_level("INFO"):
        Shopper().request("POST", "/api/v1/auth/login", json={"email": c.email, "password": "my secret attempt"})
        for path in ("/store", "/auth/me", "/health", "/healthz", "/openapi.json", "/.env", "/admin/settings"):
            r = shopper.request("GET", f"/api/v1{path}")
            for secret in (config.secret_key, config.data_key, config.razorpay_key_secret, config.razorpay_webhook_secret):
                assert secret not in r.text
    assert "my secret attempt" not in caplog.text and PASSWORD not in caplog.text


def test_logs_are_archived_encrypted(tmp_path, monkeypatch):
    from app import logs_archive
    monkeypatch.setattr(logs_archive, "FOLDER", tmp_path)
    (tmp_path / "2026-01-05.jsonl").write_text('{"ip":"203.0.113.9"}\n')
    today = utcnow().date().isoformat()
    (tmp_path / f"{today}.jsonl").write_text("{}\n")
    kept: dict[str, bytes] = {}

    class Bucket:
        class objects:
            @staticmethod
            def filter(Prefix):
                return [type("O", (), {"key": k})() for k in kept]

        def put_object(self, Key, Body):
            kept[Key] = Body
    assert logs_archive.archive(Bucket()) == 1
    (name, body), = kept.items()
    assert "2026-01-05" in name and b"203.0.113.9" not in body and b"203.0.113.9" in gzip.decompress(vault.unseal_bytes(body))
    assert not (tmp_path / "2026-01-05.jsonl").exists() and (tmp_path / f"{today}.jsonl").exists()


# --- 13 and 14: privacy and complaints -------------------------------------------------------------------------------
def test_consent_is_asked_recorded_and_cannot_be_rewritten(shopper, product, db):
    email = f"agree{next(count)}@example.com"
    body = {"name": "Asha", "email": email, "password": PASSWORD}
    for part, code in (({}, "terms_needed"), ({"accept_terms": True}, "adult_needed")):
        assert shopper.request("POST", "/api/v1/auth/register", json={**body, **part}).json()["error"]["code"] == code
    shopper.api("POST", "/auth/register", 201, json={**body, "accept_terms": True, "adult": True})
    shopper.api("PUT", "/auth/preferences", json={"marketing": True})
    shopper.api("PUT", "/auth/preferences", json={"marketing": False})
    seen = [(c["purpose"], c["granted"]) for c in shopper.api("GET", "/privacy/consents")]
    assert seen[:2] == [("marketing", False), ("marketing", True)] and ("terms", True) in seen and ("adult", True) in seen
    shopper.add(product())
    assert shopper.checkout(422, accept_terms=False)["error"]["code"] == "terms_needed"
    row = db.scalar(select(Consent).order_by(Consent.id.desc()))
    for change in ("UPDATE consents SET granted = true WHERE id = :i", "DELETE FROM consents WHERE id = :i"):
        with pytest.raises(DBAPIError), engine.begin() as raw:
            raw.execute(text(change), {"i": row.id})


def test_a_person_can_copy_and_delete_their_data(customer, product, db):
    c = customer()
    c.api("POST", "/addresses", 201, json=TN)
    o = c.buy(product())
    c.api("POST", "/privacy/export", 422, json={"password": "wrong"})
    data = c.api("POST", "/privacy/export", json={"password": PASSWORD})
    assert data["profile"]["email"] == c.email and data["orders"][0]["number"] == o["order_number"] and data["addresses"][0]["line1"] == "12 Test Street"
    assert "argon2" not in json.dumps(data) and "totp" not in json.dumps(data)
    assert c.api("POST", "/privacy/erase", 409, json={"password": PASSWORD, "confirm": "DELETE"})["error"]["code"] == "open_orders"
    db.execute(text("UPDATE orders SET status = 'delivered' WHERE number = :n"), {"n": o["order_number"]})
    db.commit()
    c.api("POST", "/privacy/erase", 422, json={"password": PASSWORD, "confirm": "yes"})
    c.api("POST", "/privacy/erase", json={"password": PASSWORD, "confirm": "delete"})
    db.expire_all()
    u = db.get(User, c.user_id)
    assert u.erased_at and c.email not in u.email and not u.phone and not u.is_active
    assert not db.scalar(select(Address).where(Address.user_id == u.id)) and not db.scalar(select(UserSession).where(UserSession.user_id == u.id))
    assert get_order(db, o).email == c.email and db.scalar(select(Invoice).where(Invoice.order_id == get_order(db, o).id))  # the law needs these
    Shopper().api("POST", "/auth/login", 401, json={"email": c.email, "password": PASSWORD})


def test_staff_handle_a_privacy_request_and_it_is_recorded(customer, staff, db):
    c = customer()
    s = staff("Owner")
    assert s.api("GET", f"/admin/customers/{c.user_id}/data")["profile"]["email"] == c.email
    staff("Support").api("GET", f"/admin/customers/{c.user_id}/data", 403)
    s.api("GET", f"/admin/customers/{s.user_id}/data", 404)  # not for staff accounts
    s.api("POST", f"/admin/customers/{c.user_id}/erase")
    assert {"privacy.copy", "privacy.erased"} <= set(db.scalars(select(AuditLog.action).where(AuditLog.actor_id == s.user_id)))


def test_old_data_is_removed_on_time(customer, product, db):
    unused, active = customer(), customer()
    o = active.buy(product())
    db.execute(text("UPDATE users SET last_active_at = now() - interval '4 years', created_at = now() - interval '5 years' WHERE id = :i"), {"i": unused.user_id})
    db.execute(text("UPDATE orders SET created_at = now() - interval '9 years', status = 'delivered' WHERE number = :n"), {"n": o["order_number"]})
    db.commit()
    privacy.tidy(db)
    db.expire_all()
    assert db.get(User, unused.user_id).erase_after and not db.get(User, unused.user_id).erased_at  # warned first
    old = get_order(db, o)
    assert old.email == "" and old.shipping_address["line1"] == "" and old.grand_total > 0
    assert db.scalar(select(Invoice).where(Invoice.order_id == old.id)).snapshot["customer"]["name"] == "Removed"
    db.execute(text("UPDATE users SET erase_after = now() - interval '1 day' WHERE id = :i"), {"i": unused.user_id})
    db.commit()
    privacy.tidy(db)
    db.expire_all()
    assert db.get(User, unused.user_id).erased_at and not db.get(User, active.user_id).erased_at


def test_complaints_have_a_number_and_a_clock(shopper, staff, db):
    t = shopper.api("POST", "/support/tickets", 201, json={"name": "Asha", "email": "asha@example.com", "subject": "Not solved", "message": "Nobody answered my first message.", "category": "grievance"})
    row = db.scalar(select(SupportTicket).where(SupportTicket.number == t["number"]))
    assert timedelta(hours=47) < row.answer_by - utcnow() <= timedelta(hours=48) and timedelta(days=29) < row.solve_by - utcnow() <= timedelta(days=30)
    assert db.scalar(select(Notification).where(Notification.recipient == "asha@example.com", Notification.subject.contains(t["number"])))
    db.execute(text("UPDATE support_tickets SET answer_by = now() - interval '1 hour' WHERE id = :i"), {"i": row.id})
    db.commit()
    assert jobs.deadlines() >= 1
    assert db.scalar(select(Notification).where(Notification.template == "staff_alert", Notification.subject.contains(t["number"]), Notification.subject.contains("late")))
    staff("Support").api("POST", f"/admin/tickets/{row.id}", json={"body": "Sorry. We are on it.", "status": "waiting"})
    db.expire_all()
    assert db.get(SupportTicket, row.id).answered_at


# --- 15: what the law wants shoppers to see ----------------------------------------------------------------------------
def test_country_of_origin_can_be_filtered_and_sorted(shopper, product, db):
    a, b = product(), product()
    db.get(Product, a.product_id).country_of_origin = "India"
    db.get(Product, b.product_id).country_of_origin = "Zambia"
    db.commit()
    page = shopper.api("GET", "/products", params={"origin": "Zambia"})
    assert [i["slug"] for i in page["items"]] == [b.product.slug]
    everything = shopper.api("GET", "/products", params={"sort": "origin", "per_page": 48})
    assert "Zambia" in json.dumps(everything["facets"]["origins"])


def test_the_legal_pages_exist_and_say_who_sells(shopper, db):
    for slug in ("terms-and-conditions", "privacy-policy", "shipping-policy", "cancellation-policy", "cancellation-refund-policy", "warranty-policy", "grievance-redressal", "contact"):
        r = shopper.request("GET", f"/api/v1/pages/{slug}")
        assert r.status_code == 200 or slug == "contact", slug
    seller = shopper.api("GET", "/store")["seller"]
    assert {"legal_name", "gstin", "grievance_officer", "grievance_title", "grievance_contact"} <= set(seller) and "nodal_contact" not in seller


def test_the_owner_hears_about_new_orders_and_gets_a_summary(shopper, product, db, monkeypatch):
    o = shopper.buy(product())
    assert db.scalar(select(Notification).where(Notification.template == "staff_alert", Notification.subject.contains(o["order_number"])))
    from datetime import UTC, datetime
    monkeypatch.setattr(jobs, "utcnow", lambda: datetime(2027, 3, 4, 4, 0, tzinfo=UTC))
    assert jobs.daily_summary() == 1 and jobs.daily_summary() == 0  # once a day
    assert store_settings.all_settings(db)["notifications"]["daily_summary"]
    assert db.scalar(select(func.count()).select_from(Order))


def test_strange_characters_are_wrong_answers_and_not_crashes(shopper, staff, db):
    """Found by fuzzing: a secret with a letter outside ASCII used to end in a server error."""
    odd = "×\u0080٣"
    assert shopper.request("GET", "/api/v1/newsletter/unsubscribe", params={"email": "a@example.com", "sig": odd}).status_code == 400
    shopper.api("POST", "/newsletter/confirm", 400, json={"email": "a@example.com", "sig": odd})
    raw = odd.encode()
    assert shopper.request("POST", "/api/v1/webhooks/razorpay", content=b"{}", headers={b"X-Razorpay-Signature": raw}).status_code in (400, 401, 403)
    assert shopper.request("POST", "/api/v1/webhooks/shipping", content=b"{}", headers={b"X-Api-Key": raw}).status_code == 401
    assert shopper.request("POST", "/api/v1/auth/logout", headers={b"X-CSRF-Token": raw}).status_code == 403
    s = staff()
    turn_on(s)
    for code in ("٣٣٣٣٣٣", "²²²²²²", "ππππππ"):
        assert Shopper().request("POST", "/api/v1/auth/login", json={"email": s.email, "password": PASSWORD, "code": code}).status_code == 401
    v = db.scalar(text("SELECT id FROM product_variants LIMIT 1"))
    assert s.request("POST", "/api/v1/admin/inventory/adjust", json={"variant_id": v, "warehouse_id": 987654, "delta": 1, "reason": "count", "note": ""}).status_code in (404, 422)
    assert s.request("POST", "/api/v1/admin/inventory/transfer", json={"variant_id": 987654, "from_warehouse_id": 1, "to_warehouse_id": 987654, "qty": 1, "note": ""}).status_code in (404, 409, 422)


def test_a_customer_cannot_break_the_owners_excel_report(customer, staff):
    """Found by fuzzing: a control character in one customer's name stopped the whole export."""
    customer().api("PUT", "/auth/profile", json={"name": "Asha\x02 =cmd()\x1f"})
    r = staff().request("GET", "/api/v1/admin/reports/customers", params={"format": "xlsx"})
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_a_part_that_does_not_exist_is_refused_politely(staff):
    """Found by the ZAP scan: this answered with a crash."""
    from app.db import SessionLocal
    from app.models import ProjectTemplate
    with SessionLocal() as db:
        t = ProjectTemplate(slug="zap", title="Zap")
        db.add(t)
        db.commit()
        tid = t.id
    r = staff().request("PUT", f"/api/v1/admin/projects/{tid}/parts", json=[{"variant_id": 987654321, "name": "x", "qty": 1}])
    assert r.status_code == 422, r.text


def test_private_files_from_before_encryption_are_sealed_once(tmp_path, monkeypatch):
    from app.integrations import storage
    from app.security import vault
    monkeypatch.setattr(storage, "ROOT", tmp_path)
    old = tmp_path / "private" / "invoices" / "a.pdf"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"%PDF Asha, 12 North Street")
    assert vault.reseal_files(only_plain=True) == 1 and b"Asha" not in old.read_bytes()
    assert vault.reseal_files(only_plain=True) == 0 and vault.unseal_bytes(old.read_bytes()).startswith(b"%PDF Asha")
