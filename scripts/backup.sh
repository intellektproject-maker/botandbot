#!/bin/sh
# Saves the database and the uploaded pictures, or puts them back. Runs in the "backup" container, so it works the same on Windows.
#   docker compose run --rm backup                                      save
#   docker compose run --rm backup list                                 list what is saved
#   docker compose run --rm -e CONFIRM=yes backup restore 20270101-0200 put one back (replaces the current data)
# With BACKUP_KEY the files are encrypted (GnuPG, AES-256). With BUCKET and the RCLONE_CONFIG_STORE_* settings (docs/deployment.md), they
# also go to a private bucket, and "restore" fetches from there. A file never leaves this machine without encryption.
set -eu
cd "${BACKUP_DIR:-/backups}"
far() { [ -n "${BUCKET:-}" ]; }
GNUPGHOME=$(mktemp -d); export GNUPGHOME; trap 'rm -rf "$GNUPGHOME"' EXIT
crypt() { printf %s "$BACKUP_KEY" | gpg --batch --yes --quiet --no-symkey-cache --pinentry-mode loopback --passphrase-fd 0 "$@"; }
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
    echo "Saved $at"; ls -lh ./*"$at"* | awk '{print $5, $9}' ;;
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
  *) echo "Use: save, list or restore DATE"; exit 1 ;;
esac
