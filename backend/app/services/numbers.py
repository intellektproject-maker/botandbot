from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import NumberSequence


def next_number(db: Session, key: str) -> int:
    """Gap-free counter: the row lock is held until the caller's transaction ends, and a rollback gives the number back."""
    stmt = insert(NumberSequence).values(key=key, value=1).on_conflict_do_update(
        index_elements=["key"], set_={"value": NumberSequence.value + 1}).returning(NumberSequence.value)
    return db.scalar(select(NumberSequence.value).from_statement(stmt).execution_options(populate_existing=True))
