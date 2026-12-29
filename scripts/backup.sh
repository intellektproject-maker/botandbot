#!/bin/sh
# Saves the database and the uploaded pictures, or puts them back. Runs in the "backup" container, so it works the same on Windows.
#   docker compose run --rm backup                                      save
#   docker compose run --rm backup list                                 list what is saved
#   docker compose run --rm -e CONFIRM=yes backup restore 20270101-0200 put one back (replaces the current data)
set -eu
cd "${BACKUP_DIR:-/backups}"
case "${1:-save}" in
  save)
    at=$(date -u +%Y%m%d-%H%M)
    pg_dump --format=custom --no-owner --no-privileges --file "db-$at.part"
    pg_restore --list "db-$at.part" | grep -q "TABLE DATA public orders" || { echo "The dump looks incomplete, so it was not kept."; rm -f "db-$at.part"; exit 1; }
    mv "db-$at.part" "db-$at.dump"
    if [ -d /media ]; then tar -czf "media-$at.part" -C /media . && mv "media-$at.part" "media-$at.tar.gz"; fi
    find . -maxdepth 1 \( -name 'db-*.dump' -o -name 'media-*.tar.gz' \) -mtime "+${KEEP_DAYS:-14}" -delete
    echo "Saved $at"; ls -lh ./*"$at"* | awk '{print $5, $9}' ;;
  list) ls -lh . | awk 'NR>1 {print $5, $9}' ;;
  restore)
    at=${2:?Give the date of the backup, such as 20270101-0200}
    [ -f "db-$at.dump" ] || { echo "There is no backup called $at. Try: list"; exit 1; }
    [ "${CONFIRM:-}" = yes ] || { echo "This replaces every order, product and customer with the ones from $at. Add -e CONFIRM=yes to go on."; exit 1; }
    pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction --exit-on-error --dbname "${PGDATABASE:?}" "db-$at.dump"
    if [ -f "media-$at.tar.gz" ] && [ -d /media ]; then tar -xzf "media-$at.tar.gz" -C /media; fi
    echo "Restored $at. Restart the api container now." ;;
  *) echo "Use: save, list or restore DATE"; exit 1 ;;
esac
