"""Creates and fills the browser-test database. Accounts here exist only in that database."""
import os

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
    from app.models import Role, utcnow
    from app.security.core import hash_password
    from app.seed import run
    with SessionLocal() as db:
        run.base(db)
        run.demo(db, full=os.environ.get("CATALOGUE") != "starter")  # the tests need the full sample catalogue
        new_user(db, email=STAFF, name="Test Owner", is_staff=True, email_verified_at=utcnow(), password_hash=hash_password(PASSWORD), roles=[db.scalar(select(Role).where(Role.name == "Owner"))])
        new_user(db, email=CUSTOMER, name="Asha Maker", email_verified_at=utcnow(), password_hash=hash_password(PASSWORD))
        db.commit()


if __name__ == "__main__":
    main()
