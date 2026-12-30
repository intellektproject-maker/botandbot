"""Runs against a real PostgreSQL database and local stand-ins for Razorpay and Shiprocket. Nothing leaves this machine."""
import importlib.util
import itertools
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

_spec = importlib.util.spec_from_file_location("doubles", Path(__file__).parents[2] / "tests" / "doubles" / "server.py")
doubles = importlib.util.module_from_spec(_spec)
sys.modules["doubles"] = doubles
_spec.loader.exec_module(doubles)
_server = doubles.serve()
_url = f"http://127.0.0.1:{_server.server_port}"
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
_base = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://shop:shop@localhost:5432/shop_test")
_worker = os.environ.get("PYTEST_XDIST_WORKER", "")  # each parallel worker gets its own database
os.environ.update(ENVIRONMENT="test", DATABASE_URL=f"{_base}_{_worker}" if _worker else _base, REDIS_URL="", SITE_URL="http://localhost:3000", SECRET_KEY="test-only-secret-key-that-is-long-enough-000", DATA_KEY="test-only-data-key-that-is-long-enough-00000",
                  STAFF_TWO_STEP="false", CHECK_LEAKED_PASSWORDS="false", TURNSTILE_SITE_KEY="", TURNSTILE_SECRET_KEY="",
                  RAZORPAY_KEY_ID=doubles.KEY_ID, RAZORPAY_KEY_SECRET=doubles.KEY_SECRET, RAZORPAY_WEBHOOK_SECRET=doubles.HOOK_SECRET, RAZORPAY_BASE_URL=_url, SHIPROCKET_EMAIL="test@example.invalid", SHIPROCKET_PASSWORD="x", SHIPROCKET_WEBHOOK_TOKEN="ship-token", SHIPROCKET_BASE_URL=_url,
                  AI_PROVIDER="", GEMINI_API_KEY="", GROQ_API_KEY="", SMTP_HOST="", RESEND_API_KEY="", GOOGLE_CLIENT_ID="", STORAGE_BACKEND="local", MEDIA_DIR=tempfile.mkdtemp())
assert "test" in os.environ["DATABASE_URL"], "Refusing to run tests on a database that is not named as a test database"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select, text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Category, InventoryLevel, Order, Product, ProductVariant, Role, TaxClass, Warehouse, utcnow  # noqa: E402
from app.security import events  # noqa: E402
from app.security.core import hash_password, limiter  # noqa: E402
from app.services import inventory, search, store_settings  # noqa: E402

count = itertools.count(1)
PASSWORD = "correct horse battery"
TN = {"name": "Asha Test", "phone": "9876543210", "line1": "12 Test Street", "city": "Coimbatore", "state_code": "33", "pincode": "641038"}
KA = {**TN, "city": "Bengaluru", "state_code": "29", "pincode": "560001"}


@pytest.fixture(scope="session", autouse=True)
def database():
    from alembic.config import Config

    from alembic import command
    if _worker:
        name = engine.url.database
        with create_engine(_base, isolation_level="AUTOCOMMIT").connect() as c:
            if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}):
                c.execute(text(f'CREATE DATABASE "{name}"'))
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    from app.seed import run
    with SessionLocal() as db:
        run.base(db)
        run.demo(db)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def fresh():
    limiter.clear()
    events._seen.clear()
    doubles.state.__init__()
    store_settings.clear_cache()
    yield


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


class Shopper(TestClient):
    """A browser: keeps cookies and sends the CSRF header."""

    def __init__(self) -> None:
        super().__init__(app, base_url="http://localhost:3000", raise_server_exceptions=False)
        self.headers["X-CSRF-Token"] = self.get("/api/v1/auth/csrf").json()["token"]

    def api(self, method: str, path: str, expect: int | None = 200, **kw):
        r = self.request(method, f"/api/v1{path}", **kw)
        if expect is not None:
            assert r.status_code == expect, f"{method} {path}: {r.status_code} {r.text[:500]}"
        return r.json() if "json" in r.headers.get("content-type", "") else r

    def add(self, v: ProductVariant, qty: int = 1, expect: int = 200, **kw):
        return self.api("POST", "/cart/items", expect, json={"variant_id": v.id, "qty": qty, **kw})

    def checkout(self, expect: int = 201, address: dict | None = None, method: str = "razorpay", key: str | None = None, **kw):
        return self.api("POST", "/checkout", expect, headers={"Idempotency-Key": key or f"key-{next(count):08d}"}, json={"email": getattr(self, "email", "guest@example.com"), "shipping_address": address or TN, "payment_method": method, "accept_terms": True, **kw})

    def verify(self, order: dict, proof: dict, expect: int = 200):
        return self.api("POST", f"/payments/{order['order_number']}/verify", expect, json=proof, headers={"X-Order-Token": order["access_token"]})

    def buy(self, v: ProductVariant, qty: int = 1, **kw) -> dict:
        self.add(v, qty)
        o = self.checkout(**kw)
        self.verify(o, doubles.state.pay(o["payment"]["razorpay_order_id"]))
        return o

    def order(self, o: dict, expect: int = 200) -> dict:
        return self.api("GET", f"/orders/{o['order_number']}", expect, headers={"X-Order-Token": o["access_token"]})


@pytest.fixture
def shopper() -> Shopper:
    return Shopper()


@pytest.fixture
def new_shopper():
    return Shopper


@pytest.fixture
def customer(db):
    """A signed-in customer with a verified email."""
    def make(verified: bool = True) -> Shopper:
        from app.api.auth import new_user
        s = Shopper()
        s.email = f"user{next(count)}@example.com"
        with SessionLocal() as d:
            u = new_user(d, email=s.email, name="Test Customer", password_hash=hash_password(PASSWORD), email_verified_at=utcnow() if verified else None)
            d.commit()
            s.user_id = u.id
        s.api("POST", "/auth/login", json={"email": s.email, "password": PASSWORD})
        return s
    return make


@pytest.fixture
def staff():
    def make(role: str = "Owner") -> Shopper:
        from app.api.auth import new_user
        s = Shopper()
        s.email = f"staff{next(count)}@example.com"
        with SessionLocal() as d:
            u = new_user(d, email=s.email, name=f"Test {role}", is_staff=True, password_hash=hash_password(PASSWORD), email_verified_at=utcnow(), roles=[d.scalar(select(Role).where(Role.name == role))])
            d.commit()
            s.user_id = u.id
        s.api("POST", "/auth/login", json={"email": s.email, "password": PASSWORD})
        return s
    return make


@pytest.fixture
def product(db):
    def make(price: float = 100, stock: int = 10, gst: int = 18, category: str = "arduino", **kw) -> ProductVariant:
        n = next(count)
        vk = {k: kw.pop(k) for k in ("sale_price", "min_qty", "max_qty", "low_stock_threshold", "cost_price") if k in kw}
        p = Product(name=f"Test part {n}", slug=f"test-part-{n}", status="active", hsn_code="8543", category_id=db.scalar(select(Category.id).where(Category.slug == category)), tax_class_id=db.scalar(select(TaxClass.id).where(TaxClass.rate == gst)), published_at=utcnow(),
                    variants=[ProductVariant(sku=f"T-{n}", price=Decimal(str(price)), **vk)], **kw)
        db.add(p)
        search.reindex(db, p)
        v = p.variants[0]
        if stock:
            inventory.adjust(db, v.id, warehouse(db).id, stock, kind="opening")
        db.commit()
        return v
    return make


def warehouse(db) -> Warehouse:
    return db.scalar(select(Warehouse).where(Warehouse.code == "CBE"))


def levels(db, v) -> tuple[int, int]:
    db.expire_all()
    rows = db.scalars(select(InventoryLevel).where(InventoryLevel.variant_id == v.id)).all()
    return sum(r.on_hand for r in rows), sum(r.reserved for r in rows)


def get_order(db, o: dict) -> Order:
    db.expire_all()
    return db.scalar(select(Order).where(Order.number == o["order_number"]))
