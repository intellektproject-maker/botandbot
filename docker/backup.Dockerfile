# The nightly backup on a host with cron jobs, such as Railway. It saves the database, sends the file to a private bucket, and stops.
# Build from the root of the repository: docker build -f docker/backup.Dockerfile .
FROM postgres:18-alpine
# /media goes, because it is an empty system folder here: the pictures are backed up by the store itself (app/uploads_backup.py).
RUN apk add --no-cache rclone && rm -rf /media && mkdir -p /backups && touch /etc/rclone.conf && chown postgres /backups
COPY --chmod=0755 scripts/backup.sh /usr/local/bin/store-backup
USER postgres
ENV BACKUP_DIR=/backups RCLONE_CONFIG=/etc/rclone.conf
ENTRYPOINT ["store-backup"]
CMD ["save"]
