"""Copies uploaded pictures and files to a private bucket. Files never change after an upload, so only new ones travel.
The worker does this every six hours. To put missing files back:  python -m app.uploads_backup restore"""
import logging
import sys
from datetime import datetime
from typing import Any

from .config import config
from .integrations.storage import ROOT

log = logging.getLogger("shop.worker")
PREFIX = "uploads/"
PROOF = "checks/restore.txt"  # scripts/backup.sh writes it each time a new backup was put back into an empty database as a test
STAMP = "uploads-last-run.txt"  # its time in the bucket shows that the copies still work, also when there was nothing new


def _bucket() -> Any:
    import boto3
    from botocore.config import Config
    return boto3.resource("s3", endpoint_url=config.uploads_backup_endpoint, aws_access_key_id=config.uploads_backup_key_id, aws_secret_access_key=config.uploads_backup_secret, region_name=config.uploads_backup_region,
                          config=Config(s3={"addressing_style": config.uploads_backup_style}, request_checksum_calculation="when_required", response_checksum_validation="when_required")).Bucket(config.uploads_backup_bucket)


def wanted() -> bool:
    return bool(config.uploads_backup_bucket) and config.storage_backend == "local"


def save() -> int:
    if not wanted():
        return 0
    bucket, sent = _bucket(), 0
    there = {o.key: o.size for o in bucket.objects.filter(Prefix=PREFIX)}
    files = [p for p in ROOT.rglob("*") if p.is_file() and not p.is_relative_to(ROOT / "private" / "logs")]  # logs_archive.py keeps those
    for path in files:
        key = PREFIX + path.relative_to(ROOT).as_posix()
        if there.get(key) != path.stat().st_size:
            bucket.upload_file(str(path), key)
            sent += 1
    bucket.put_object(Key=STAMP, Body=f"{len(files)} files in the store, {sent} new ones copied\n".encode())
    return sent


def last_database_backup() -> datetime | None:
    """When the newest copy of the database arrived. None when this bucket does not hold any (scripts/backup.sh writes them)."""
    return max((o.last_modified for o in _bucket().objects.filter(Prefix="db-")), default=None) if wanted() else None


def last_restore_test() -> tuple[datetime, str] | None:
    """When a backup was last put back as a test, and what was in it."""
    found = next(iter(_bucket().objects.filter(Prefix=PROOF)), None) if wanted() else None
    return (found.last_modified, found.get()["Body"].read(500).decode(errors="replace").strip()) if found else None


def forget(key: str) -> None:
    """A deleted private file must leave the copies too."""
    if wanted():
        _bucket().Object(PREFIX + "private/" + key).delete()


def restore() -> int:
    back, root = 0, ROOT.resolve()
    for o in _bucket().objects.filter(Prefix=PREFIX):
        path = (root / o.key.removeprefix(PREFIX)).resolve()
        if path.is_relative_to(root) and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            o.Object().download_file(str(path))
            back += 1
    return back


if __name__ == "__main__":
    if not wanted():
        sys.exit("Set the UPLOADS_BACKUP_ settings first. See docs/deployment.md.")
    if sys.argv[1:] == ["restore"]:
        print(f"Put {restore()} files back.")
    else:
        print(f"Sent {save()} new files to the bucket.")
