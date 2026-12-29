# The nightly backup on a host with cron jobs, such as Railway. It saves the database, sends the file to a private bucket, and stops.
# Build from the root of the repository: docker build -f docker/backup.Dockerfile .
FROM postgres:18-alpine
RUN apk add --no-cache rclone && mkdir -p /backups && chown postgres /backups
COPY --chmod=0755 scripts/backup.sh /usr/local/bin/store-backup
USER postgres
ENV BACKUP_DIR=/backups
ENTRYPOINT ["store-backup"]
CMD ["save"]
