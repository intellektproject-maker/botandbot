"""Creates and fills the browser-test database. Accounts here exist only in that database."""
import os

import pyotp
from sqlalchemy import create_engine, select, text

from app.config import config

STAFF, CUSTOMER, PASSWORD = "owner@example.com", "maker@example.com", "browser-test-password"  # noqa: S105 - test accounts


def main() -> None:
    base, name = config.database_url.rsplit("/", 1)
    assert "e2e" in name or "test" in name
    with create_engine(f"{base}/postgres", isolation_level="AUTOCOMMIT").connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}):
            c.execute(text(f'CREATE DATABASE "{name}"'))
    from alembic.config import Config

    from alembic import command
    from app.db import SessionLocal, engine
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    from app.api.auth import new_user
    from app.models import Product, Role, utcnow
    from app.security.core import hash_password, sign
    from app.seed import run
    with SessionLocal() as db:
        run.base(db)
        run.demo(db, full=os.environ.get("CATALOGUE") != "starter")  # the tests need the full sample catalogue
        owner = dict(is_staff=True, email_verified_at=utcnow(), password_hash=hash_password(PASSWORD), roles=[db.scalar(select(Role).where(Role.name == "Owner"))])
        # The owner has two-step sign-in, and uses known recovery codes because the tests sign in at the same moment. The new owner still has to set it up.
        new_user(db, email=STAFF, name="Test Owner", totp_secret=pyotp.random_base32(), totp_enabled=True, recovery_codes=[sign(f"E2E00-CODE{n:02d}", "recovery") for n in range(100)], **owner)
        new_user(db, email="new-owner@example.com", name="New Owner", **owner)
        new_user(db, email=CUSTOMER, name="Asha Maker", email_verified_at=utcnow(), password_hash=hash_password(PASSWORD))
        for slug, origin in (("hc-sr04-ultrasonic-distance-sensor", "China"), ("build-your-own-robot-kit", "India")):  # invented for the filter test. The sample catalogue leaves origins empty
            db.scalar(select(Product).where(Product.slug == slug)).country_of_origin = origin
        db.commit()


if __name__ == "__main__":
    main()
