"""Keeps the access and security log for 400 days. CERT-In asks for 180 days and the DPDP Rules for one year, and hosts keep far less.
Each day is one file. After midnight UTC the worker compresses it, encrypts it with DATA_KEY and copies it to the private backup bucket.
To read a day:  python -m app.logs_archive 2027-01-31"""
import gzip
import logging
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

from .config import config
from .integrations.storage import ROOT
from .security.vault import seal_bytes, unseal_bytes

FOLDER, PREFIX = ROOT / "private" / "logs", "logs/"
KEEP_DAYS, LOCAL_DAYS = 400, 14


class DayFile(logging.Handler):
    """Appends each line to today's file. The API and the worker can both write, because each line is one short append."""

    def __init__(self) -> None:
        super().__init__()
        FOLDER.mkdir(parents=True, exist_ok=True)
        self._day, self._file = "", None  # type: tuple[str, TextIO | None]

    def emit(self, record: logging.LogRecord) -> None:
        try:
            day = datetime.now(UTC).date().isoformat()
            if day != self._day or self._file is None:
                if self._file:
                    self._file.close()
                self._day, self._file = day, (FOLDER / f"{day}.jsonl").open("a", encoding="utf-8")
            self._file.write(self.format(record) + "\n")
            self._file.flush()
        except OSError:
            self.handleError(record)


def _old(name: str, days: int) -> bool:
    try:
        return datetime.fromisoformat(name[:10]).date() < datetime.now(UTC).date() - timedelta(days=days)
    except ValueError:
        return False


def archive(bucket: Any = None) -> int:
    from .uploads_backup import _bucket, wanted
    far = bucket or (_bucket() if wanted() else None)
    sent = 0
    there = {o.key for o in far.objects.filter(Prefix=PREFIX)} if far else set()
    for path in sorted(FOLDER.glob("*.jsonl")) if FOLDER.exists() else []:
        if not _old(path.name, 0):
            continue  # today is still being written
        key = f"{PREFIX}{path.stem}.jsonl.gz.enc"
        if far and key not in there:
            far.put_object(Key=key, Body=seal_bytes(gzip.compress(path.read_bytes())))
            there.add(key)
            sent += 1
        if _old(path.name, LOCAL_DAYS if key in there else KEEP_DAYS):
            path.unlink()
    if far:
        for key in there:
            if _old(key.removeprefix(PREFIX), KEEP_DAYS):
                far.Object(key).delete()
    return sent


def read(day: str, bucket: Any = None) -> str:
    path = FOLDER / f"{datetime.fromisoformat(day).date().isoformat()}.jsonl"
    if path.exists():
        return path.read_text(encoding="utf-8")
    from .uploads_backup import _bucket
    return gzip.decompress(unseal_bytes((bucket or _bucket()).Object(f"{PREFIX}{path.stem}.jsonl.gz.enc").get()["Body"].read())).decode()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not config.data_key:
        sys.exit("Use: python -m app.logs_archive 2027-01-31")
    sys.stdout.write(read(sys.argv[1]))
