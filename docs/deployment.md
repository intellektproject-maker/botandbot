# Deployment

The store runs on Railway today. It also runs on any Linux server with Docker, from the same files.

## Railway (in use)

Project "robotics website", environment production, region Singapore. The service `Intellekt-Genie-Website` in the same project is the company site. Leave it alone.

| Service | Source | Settings that matter |
| --- | --- | --- |
| `store-db` | Railway's PostgreSQL 18 | Has a volume. Reached only inside the project |
| `store-api` | This repository, root folder `backend` | Runs `alembic upgrade head` before each release. Health check `/health/ready`. Volume `store-media` at `/data/media`. No public address |
| `store-web` | This repository, root folder `frontend` | Health check `/healthz`. Port 3000. The only public service |
| `store-backup` | This repository, `docker/backup.Dockerfile` | Runs every night at 20:30 UTC, which is 2:00 AM in India |
| `store-backups` | Railway bucket, private | Database copies, and uploaded pictures under `uploads/` |

### Release a new version

1. Push to `main` and wait until the five checks on GitHub are green.
2. In Railway, open `store-api` and choose **Deploy latest commit**. Directly after it, do the same for `store-web`, and for `store-backup` if its files changed.

Railway puts the new version live only after its health check passes, so a broken build leaves the old one running. To go back, open **Deployments**, find the last good one, and choose **Rollback**.

To make releases automatic, install [Railway's GitHub app](https://github.com/apps/railway-app/installations/select_target) on the `intellektproject-maker` account and give it this repository. Then turn on **Wait for CI** in each service.

### Variables

Set them in the service's **Variables** tab, never in the repository.

| Service | Name | Value |
| --- | --- | --- |
| store-api | `ENVIRONMENT` | `production` |
| store-api | `DATABASE_URL` | By reference to `store-db`, starting with `postgresql+psycopg://` |
| store-api, store-web | `SITE_URL` | The public address with `https://` and no slash at the end. Write it out, and do not use `${{store-web.RAILWAY_PUBLIC_DOMAIN}}`: Railway changes that by itself when a domain is added, and the store then refuses every form from the old address |
| store-api | `SECRET_KEY` | At least 32 random characters. In Railway, type `${{secret(48)}}` and it makes them |
| store-api | `DATA_KEY` | The same way, another value. Encrypts phone numbers, addresses and private files. **Keep a copy in a password manager.** Without it, that data is lost |
| store-api | `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Free robot check, see [cloudflare.md](cloudflare.md) |
| store-web | `CLIENT_IP_HEADER` | `x-real-ip` on Railway, with or without Cloudflare. Railway writes it and replaces what a client sends. On other hosting, leave it out and set `TRUSTED_PROXY_COUNT`: how many of your own machines add to `x-forwarded-for` |
| store-web | `ORIGIN_KEY` | Closes the direct address once Cloudflare is in front |
| store-api | `MEDIA_DIR` | `/data/media` |
| store-api | `UPLOADS_BACKUP_BUCKET`, `_ENDPOINT`, `_KEY_ID`, `_SECRET` | By reference to the bucket |
| store-web | `API_URL` | The private address of `store-api` with its port |
| store-web | `ALLOW_INDEXING` | `false` until launch day, then `true` |
| store-backup | `BACKUP_KEY` | At least 32 random characters. Encrypts the backups. **Keep a copy in a password manager.** The backup refuses to run without it |
| store-backup | `PGHOST`, `PGUSER`, `PGDATABASE`, `PGPASSWORD` | By reference to `store-db` |
| store-backup | `BUCKET`, `KEEP_DAYS`, `RCLONE_CONFIG_STORE_TYPE`, `_PROVIDER`, `_ENDPOINT`, `_ACCESS_KEY_ID`, `_SECRET_ACCESS_KEY` | The bucket by reference, and 30 days |

Keys for Razorpay, email, Shiprocket and the assistant are listed in the [launch checklist](launch-checklist.md). The full list with defaults is in `backend/app/config.py`.

### Run a one-off command

Railway runs the pre-deploy command of `store-api` once per release. To run something once, such as making a new sign-in link for an owner, change it for one deploy:

```
sh -c 'alembic upgrade head && python -m app.seed create-admin owner@example.com'
```

Read the result in the deploy log, then set the command back to `alembic upgrade head`. With the [Railway CLI](https://docs.railway.com/cli), `railway ssh --service store-api` is easier.

## Connect botnbot.in

Follow [cloudflare.md](cloudflare.md). It brings the domain, the certificate, the firewall and the robot check in one go, for free. Then:

1. Change the webhook addresses at Razorpay and Shiprocket to the ones below.
2. Everyone signs in again once, because the address changed.
3. Check `https://botnbot.in/healthz`, sign in, and place one test order.

## Webhooks

| From | Address | Secret |
| --- | --- | --- |
| Razorpay | `https://botnbot.in/api/v1/webhooks/razorpay` | `RAZORPAY_WEBHOOK_SECRET`, the same text as in the Razorpay dashboard |
| Shiprocket | `https://botnbot.in/api/v1/webhooks/shipping` | `SHIPROCKET_WEBHOOK_TOKEN`, which Shiprocket sends in the `x-api-key` header |

Razorpay events: `payment.authorized`, `payment.captured`, `payment.failed`, `order.paid`, `refund.processed`, `refund.failed`. Shiprocket refuses addresses with its own name in them, which is why the address says "shipping".

## One Linux server instead

Any server with 2 GB of memory and Docker is enough to start. Caddy gets the HTTPS certificate by itself.

1. Point an A record for `botnbot.in`, and one for `www`, at the server. Open ports 80 and 443.
2. On the server:

```
git clone https://github.com/intellektproject-maker/botandbot && cd botandbot
cp .env.production.example .env.production     # fill in, and keep it on this server only
docker compose -f docker-compose.yml -f infrastructure/compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.yml -f infrastructure/compose.prod.yml --env-file .env.production exec api python -m app.seed create-admin you@example.com
```

3. Back up every night with cron, and copy `backups/` to another place:

```
30 20 * * * cd /root/botandbot && docker compose -f docker-compose.yml -f infrastructure/compose.prod.yml --env-file .env.production run --rm backup
```

To update: `git pull`, then the same `up -d --build` command. Database changes run by themselves when the API starts.

## Pictures in a public bucket

The store keeps uploaded pictures on its own disk, which is enough up to Railway's 5 GB volume limit on the Hobby plan. Above that, use Cloudflare R2 or Amazon S3: set `STORAGE_BACKEND=s3` and the `S3_*` values on `store-api`, and `MEDIA_HOST` on `store-web` before its build. Copy the old files with `rclone` first. Railway's own buckets cannot be public, so they do not work for this.
