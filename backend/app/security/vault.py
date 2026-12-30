"""Encrypts personal details before they reach the database or the disk.

DATA_KEY holds one or more random strings, separated by commas. The first one encrypts, and all of them can decrypt, so a key
can be replaced: put the new key in front, run `python -m app.security.vault`, then take the old key out.
A copy of the database, or of a backup, is useless for these fields without the key."""
import base64
import hashlib
import hmac
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from sqlalchemy import Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator

from ..config import config

MARK = "enc1:"
HIDDEN = {"phone", "line1", "line2"}  # what is encrypted inside address and invoice records


@lru_cache
def _keys() -> tuple[MultiFernet, bytes]:
    raw = [k.strip() for k in config.data_key.split(",") if k.strip()] or [f"local:{config.secret_key}"]
    box = MultiFernet([Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"store-data:" + k.encode()).digest())) for k in raw])
    return box, hashlib.sha256(b"store-search:" + raw[0].encode()).digest()


def seal(value: str | None) -> str | None:
    if not value or value.startswith(MARK):
        return value
    return MARK + _keys()[0].encrypt(value.encode()).decode()


def unseal(value: str | None) -> str | None:
    if not value or not value.startswith(MARK):
        return value  # written before encryption was turned on
    try:
        return _keys()[0].decrypt(value[len(MARK):].encode()).decode()
    except InvalidToken as e:
        raise RuntimeError("DATA_KEY does not match the stored data. Put the original key back.") from e


def seal_bytes(data: bytes) -> bytes:
    return MARK.encode() + _keys()[0].encrypt(data)


def unseal_bytes(data: bytes) -> bytes:
    return _keys()[0].decrypt(data[len(MARK):]) if data.startswith(MARK.encode()) else data


def finder(value: str | None) -> str | None:
    """A keyed fingerprint of a phone number, so staff can find an order by the full number without it being readable."""
    digits = "".join(c for c in value or "" if c.isdigit())[-10:]
    return hmac.new(_keys()[1], digits.encode(), hashlib.sha256).hexdigest()[:32] if len(digits) == 10 else None


def _walk(value: Any, change: Any) -> Any:
    if isinstance(value, dict):
        return {k: change(v) if k in HIDDEN and isinstance(v, str) else _walk(v, change) for k, v in value.items()}
    return [_walk(v, change) for v in value] if isinstance(value, list) else value


class Sealed(TypeDecorator):
    """A text column that is encrypted in the database and readable in the code."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        return seal(value)

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        return unseal(value)


class SealedJSON(TypeDecorator):
    """A JSON column whose phone numbers and street lines are encrypted. The rest, such as the state, stays searchable."""
    impl = JSONB
    cache_ok = True

    def coerce_compared_value(self, op: Any, value: Any) -> Any:
        return self.impl.coerce_compared_value(op, value)

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        return _walk(value, seal)

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        return _walk(value, unseal)


# Table, columns. The second list holds JSON columns.
SEALED = {"users": (["phone", "totp_secret"], []), "addresses": (["phone", "line1", "line2"], []), "orders": (["phone"], ["shipping_address", "billing_address"]),
          "quotations": (["phone"], []), "invoices": ([], ["snapshot"]), "credit_notes": ([], ["snapshot"]), "notifications": (["link"], [])}
FINDERS = ("users", "orders")


def reseal(connection: Any, undo: bool = False) -> int:
    """Encrypts every row with the first key, or decrypts it with `undo`. Safe to run again. Used by the migration and after a key change."""
    import json

    from sqlalchemy import text
    done, lock = 0, (lambda v: v) if undo else seal
    for table, (plain, docs) in SEALED.items():
        cols = [*plain, *docs]
        for row in connection.execute(text(f"SELECT id, {', '.join(cols)} FROM {table}")).mappings().all():  # noqa: S608 - names from the list above
            new: dict[str, Any] = {c: lock(unseal(row[c])) for c in plain}
            new |= {c: json.dumps(_walk(_walk(row[c], unseal), lock)) for c in docs}
            sets = [f"{c} = :{c}" for c in plain] + [f"{c} = CAST(:{c} AS jsonb)" for c in docs]
            if table in FINDERS:
                new["phone_key"], sets = finder(unseal(row["phone"])), [*sets, "phone_key = :phone_key"]
            connection.execute(text(f"UPDATE {table} SET {', '.join(sets)} WHERE id = :id"), {**new, "id": row["id"]})  # noqa: S608
            done += 1
    return done


def reseal_files(only_plain: bool = False) -> int:
    """The worker calls this once a day with only_plain, because a host may run the database update without the disk of the store."""
    from ..integrations.storage import ROOT
    done = 0
    for path in (ROOT / "private").rglob("*"):
        if path.is_file() and path.suffix == ".pdf" and not (only_plain and path.read_bytes()[:len(MARK)] == MARK.encode()):
            path.write_bytes(seal_bytes(unseal_bytes(path.read_bytes())))
            done += 1
    return done


if __name__ == "__main__":
    from ..db import engine
    with engine.begin() as c:
        print(f"Encrypted {reseal(c)} rows and {reseal_files()} files with the first key.")
