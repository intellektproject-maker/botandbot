from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import config

engine = create_engine(config.database_url, pool_pre_ping=True, pool_size=10, max_overflow=30, pool_timeout=10)  # security/gate.py lets 20 requests run at once, with up to two connections each
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
