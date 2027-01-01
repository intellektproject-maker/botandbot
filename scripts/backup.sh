#!/bin/sh
# Saves the database and the uploaded pictures, or puts them back. Runs in the "backup" container, so it works the same on Windows.
#   docker compose run --rm backup                                      save
#   docker compose run --rm backup list                                 list what is saved
#   docker compose run --rm backup check 20270101-0200                  put one back into an empty database, only to see that it works
#   docker compose run --rm -e CONFIRM=yes backup restore 20270101-0200 put one back (replaces the current data)
# Every "save" ends with a "check" of the copy it has just made. CHECK=no leaves that out.
# With BACKUP_KEY the files are encrypted (GnuPG, AES-256). With BUCKET and the RCLONE_CONFIG_STORE_* settings (docs/deployment.md), they
# also go to a private bucket, and "restore" fetches from there. A file never leaves this machine without encryption.
set -eu
cd "${BACKUP_DIR:-/backups}"
far() { [ -n "${BUCKET:-}" ]; }
GNUPGHOME=$(mktemp -d); export GNUPGHOME; trap 'rm -rf "$GNUPGHOME"' EXIT
crypt() { printf %s "$BACKUP_KEY" | gpg --batch --yes --quiet --no-symkey-cache --pinentry-mode loopback --passphrase-fd 0 "$@"; }
as_postgres() { if [ "$(id -u)" = 0 ]; then su postgres -s /bin/sh -c "export PATH=$PATH; $1"; else sh -c "$1"; fi; }  # a database server never runs as root
check() {  # the copy comes from where it is kept, goes into a new empty database in this container, and is counted. The real database is not touched
  t=$GNUPGHOME/check; mkdir "$t"; began=$(date +%s)  # inside the folder that is cleared at the end
  if far; then rclone copyto "store:$BUCKET/db-$1.dump.gpg" "$t/db.gpg"; elif [ -f "db-$1.dump.gpg" ]; then cp "db-$1.dump.gpg" "$t/db.gpg"; else cp "db-$1.dump" "$t/db"; fi
  if [ -f "$t/db.gpg" ]; then crypt --decrypt --output "$t/db" "$t/db.gpg" || { echo "Backup $1 does NOT open. It is damaged, or BACKUP_KEY is not the key it was made with."; exit 1; }; fi
  if [ "$(id -u)" = 0 ]; then chmod 711 "$GNUPGHOME"; chown -R postgres "$t"; fi
  here="env -u PGPASSWORD -u PGDATABASE -u PGPORT -u PGSSLMODE PGHOST=$t PGUSER=check"
  ok=0
  as_postgres "set -e; initdb -D $t/pg -U check -A trust -E UTF8 --no-sync >/dev/null; pg_ctl -D $t/pg -l $t/log -w -o \"-k $t -c listen_addresses='' -c fsync=off\" start >/dev/null
    $here createdb copy; $here pg_restore --no-owner --no-privileges --exit-on-error --dbname copy $t/db
    $here psql -d copy -AtX -v ON_ERROR_STOP=1 -c \"select (select count(*) from products) || ' products, ' || (select count(*) from orders) || ' orders, ' || (select count(*) from users) || ' accounts, version ' || (select version_num from alembic_version)\" >$t/count" || ok=1
  as_postgres "pg_ctl -D $t/pg -m immediate stop >/dev/null 2>&1" || true
  if [ "$ok" = 0 ]; then found="Backup $1 works: put back into an empty database in $(( $(date +%s) - began )) seconds, with $(cat "$t/count")"; fi
  [ "$ok" = 0 ] || { echo "Backup $1 could NOT be put back. Look at the lines above."; exit 1; }
  echo "$found"
  if far; then echo "$found" | rclone rcat "store:$BUCKET/checks/restore.txt" --s3-no-check-bucket; fi  # its time tells the store that the check still runs
}
key=${BACKUP_KEY:-}
if far && [ "${#key}" -lt 32 ]; then echo "Set BACKUP_KEY to at least 32 random characters first. Backups hold customer data, so they are not sent anywhere without encryption."; exit 1; fi
case "${1:-save}" in
  save)
    at=$(date -u +%Y%m%d-%H%M)
    pg_dump --format=custom --no-owner --no-privileges --file "db-$at.part"
    pg_restore --list "db-$at.part" | grep -q "TABLE DATA public orders" || { echo "The dump looks incomplete, so it was not kept."; rm -f "db-$at.part"; exit 1; }
    mv "db-$at.part" "db-$at.dump"
    if [ -d /media ]; then tar -czf "media-$at.part" -C /media . && mv "media-$at.part" "media-$at.tar.gz"; fi
    if [ -n "${BACKUP_KEY:-}" ]; then
      for f in "db-$at.dump" "media-$at.tar.gz"; do
        [ -f "$f" ] || continue
        crypt --symmetric --cipher-algo AES256 --output "$f.gpg" "$f"
        [ "$(crypt --decrypt "$f.gpg" | sha256sum | cut -d' ' -f1)" = "$(sha256sum "$f" | cut -d' ' -f1)" ] || { echo "The encrypted file does not open again, so it was not kept."; rm -f "$f" "$f.gpg"; exit 1; }
        rm -f "$f"
      done
    fi
    find . -maxdepth 1 \( -name 'db-*.dump*' -o -name 'media-*.tar.gz*' \) -mtime "+${KEEP_DAYS:-14}" -delete
    if far; then
      for f in *"$at"*.gpg; do rclone copyto "$f" "store:$BUCKET/$f" --s3-no-check-bucket; done
      rclone lsf "store:$BUCKET" --files-only --include "db-$at.dump.gpg" | grep -qx "db-$at.dump.gpg" || { echo "The backup did not reach the bucket."; exit 1; }
      rclone delete "store:$BUCKET" --min-age "${KEEP_DAYS:-14}d" --include 'db-*.dump*' --include 'media-*.tar.gz*'
      for f in $(rclone lsf "store:$BUCKET" --files-only --max-depth 1 --include 'db-*.dump' --include 'media-*.tar.gz'); do  # from before encryption was turned on
        rclone copyto "store:$BUCKET/$f" "$f" && crypt --symmetric --cipher-algo AES256 --output "$f.gpg" "$f" && rclone copyto "$f.gpg" "store:$BUCKET/$f.gpg" --s3-no-check-bucket && rclone deletefile "store:$BUCKET/$f" && echo "Encrypted the older backup $f"
        rm -f "$f"
      done
    fi
    echo "Saved $at"; ls -lh ./*"$at"* | awk '{print $5, $9}'
    if [ "${CHECK:-yes}" = yes ]; then check "$at"; fi ;;
  check) check "${2:?Give the date of the backup, such as 20270101-0200}" ;;
  list) if far; then rclone lsl "store:$BUCKET" --max-depth 1 | awk '{print $1, $4}'; else ls -lh . | awk 'NR>1 {print $5, $9}'; fi ;;
  restore)
    at=${2:?Give the date of the backup, such as 20270101-0200}
    if far; then rclone copy "store:$BUCKET" . --max-depth 1 --include "*-$at.*"; fi
    [ -f "db-$at.dump" ] || [ -f "db-$at.dump.gpg" ] || { echo "There is no backup called $at. Try: list"; exit 1; }
    [ "${CONFIRM:-}" = yes ] || { echo "This replaces every order, product and customer with the ones from $at. Add -e CONFIRM=yes to go on."; exit 1; }
    for f in "db-$at.dump" "media-$at.tar.gz"; do
      if [ -f "$f.gpg" ]; then [ -n "${BACKUP_KEY:-}" ] || { echo "This backup is encrypted. Set BACKUP_KEY to the key it was made with."; exit 1; }; crypt --decrypt --output "$f" "$f.gpg"; fi
    done
    pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction --exit-on-error --dbname "${PGDATABASE:?}" "db-$at.dump"
    if [ -f "media-$at.tar.gz" ] && [ -d /media ]; then tar -xzf "media-$at.tar.gz" -C /media; fi
    for f in "db-$at.dump" "media-$at.tar.gz"; do if [ -f "$f.gpg" ]; then rm -f "$f"; fi; done
    echo "Restored $at. Restart the api container now." ;;
  *) echo "Use: save, list, check DATE or restore DATE"; exit 1 ;;
esac
