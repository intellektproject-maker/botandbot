# Operations

## Is it healthy?

| Check | Good answer |
| --- | --- |
| `https://<store>/healthz` | 200 from the web app |
| `/health/ready` on the API, inside the project | 200 when the database answers |
| Admin, **Payments and refunds**, **Messages from Razorpay** tab | No failed rows |
| Admin, **Audit log**, **Emails and messages** tab | Nothing stuck in "failed" |
| Railway, `store-backup` | Last run succeeded |
| Admin, **Security** | Nothing red under "Protection", no unknown staff sign-in |

GitHub checks the store and its certificate several times a day (`.github/workflows/uptime.yml`) and emails you when it fails. Twice an hour is planned, but GitHub skips many runs, and gaps of six to eight hours have happened. Do not rely on it alone once the store is open: point a free monitor such as UptimeRobot at `/healthz` every five minutes. In Railway, turn on notifications for failed deploys and set a spending limit under **Workspace**, **Usage**.

Logs are in Railway under each service. A copy of each day goes encrypted into the bucket under `logs/` and stays 400 days. To read one, run `python -m app.logs_archive 2027-01-31` in `store-api`. Logs hold a request id, the address and the time. They never hold passwords, keys, card data or request contents. Every answer from the API carries its request id in the `X-Request-ID` header, so you can find the matching line.

## Background jobs

They run inside `store-api`, every so often:

| Job | Every | What it does |
| --- | --- | --- |
| deliver | 10 seconds | Sends waiting emails and messages, and tries failed ones again |
| expire_orders | 1 minute | Cancels unpaid orders and puts their stock back |
| reconcile_payments | 5 minutes | Asks Razorpay about payments it has not heard back on |
| back_in_stock | 5 minutes | Tells customers who asked |
| reconcile_refunds | 15 minutes | Asks Razorpay about open refunds |
| poll_tracking | 30 minutes | Asks Shiprocket about parcels on the way |
| abandoned_carts | 1 hour | One reminder, only to customers who agreed |
| uploads_backup, low_stock_digest | 6 hours | Copies new pictures to the bucket, and emails staff about low stock |
| security_watch | 5 minutes | Emails staff when the security log looks like an attack, or when someone's access changed |
| daily_summary | Morning, 8 AM India time | Yesterday's orders and sales, and what waits for you |
| backup_watch | 2 hours | Warns by email and in **Security** when the newest backup is older than 30 hours, or could not be put back as a test |
| deadlines | 1 hour | Reminds staff of complaints: answer in 48 hours, solution in a month |
| archive_logs | 6 hours | Encrypts finished days of the log and copies them to the bucket |
| privacy_tidy | 1 day | Removes data whose time is over, and accounts that nobody used for 3 years, after a warning by email |
| cleanup | 1 day | Deletes old sessions, tokens and guest carts |

Orders and messages are locked row by row, and each message has a one-time key. A second copy of the API therefore cancels nothing twice and sends nothing twice.

## Backups

| What | When | Where | Kept |
| --- | --- | --- | --- |
| Database | Every night, 2:00 AM India time | `store-backups`, `db-<date>-<time>.dump.gpg`, encrypted with `BACKUP_KEY` | 30 days |
| Uploaded pictures | Every 6 hours, and when the API starts. The time of `uploads-last-run.txt` in the bucket shows the last run | `store-backups`, `uploads/` | For good |

Every night `store-backup` also proves that the new backup works. It fetches the file from the bucket, decrypts it, puts it back into an empty database inside its own container, and counts products, orders and accounts. That database goes away with the container. The live store is not touched. The result is in its log, in `checks/restore.txt` in the bucket, and in the admin under **Security**. To test an older one, run `store-backup check 20270101-2030`.

You can lose at most one day of orders with this schedule. Razorpay keeps its own record of every payment. For less, run `store-backup` more often by changing its cron schedule.

### Restore the database

This replaces every order, product and customer with the ones from the backup. `BACKUP_KEY` on `store-backup` and `DATA_KEY` on `store-api` must be the ones from the day of the backup.

**On Railway**

1. Take a fresh backup first: open `store-backup` and choose **Run now**.
2. Stop `store-api`, so that no new order arrives during the restore.
3. Set `CONFIRM=yes` on `store-backup`, and its start command to `store-backup restore 20270101-2030`, with the date from the bucket.
4. Run it, and read the log. It ends with "Restored".
5. Remove `CONFIRM` and the start command, and start `store-api` again.

**With Docker**

```
docker compose run --rm backup list     # BACKUP_KEY comes from .env
docker compose run --rm -e CONFIRM=yes backup restore 20270101-2030
docker compose restart api
```

### Restore uploaded pictures

In `store-api`: `python -m app.uploads_backup restore`. It copies only the files that are missing.

The nightly test does not replace practice. Every three months, restore one backup together with its `DATA_KEY` on your own computer or in a second Railway environment, start the store on it and open an order. The test at night cannot see whether you still have the keys.

## When something fails

| Problem | First step | Then |
| --- | --- | --- |
| Site down after a release | Railway, **Deployments**, roll back | Read the failed build's log |
| Payments fail for everyone | Look at [Razorpay's status](https://status.razorpay.com) | Search the log of `store-api` for "Razorpay refused": it holds Razorpay's own reason. "Authentication failed" means that `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` are not a pair. Orders wait unpaid, and nothing is lost |
| Paid, but the order is unpaid | Admin, **Check with Razorpay now** | Look for a failed row under **Messages from Razorpay** |
| Courier booking fails | Read the message on the order | Book by hand with "I booked the courier myself" |
| Emails do not go out | Admin, **Emails and messages** | Check the Resend key and its daily limit. Messages go out by themselves later, for up to five tries |
| A key may have leaked | Make a new one at the provider and replace it in Railway | Delete the old one. For `SECRET_KEY`, everyone signs in again |
| A staff member lost their phone | They use one of their recovery codes | Without codes: `python -m app.seed reset-two-step name@example.com` in `store-api` |
| A staff login has an address that nobody reads | Admin sign-in | `python -m app.seed change-login old@example.com new@example.com` in `store-api`. Nothing is sent to the old address. Password and two-step sign-in stay |
| The store gets another name | Settings, Branding changes the name in the header, emails and invoices | The name inside pages, guides, FAQs and products changes too with `python -m app.seed rename-store "New name"`. Old orders keep the old name. The sharing picture (admin, Pictures, "Link preview in WhatsApp and social apps") has the name drawn on it: upload a new one |
| The API answers "The store is very busy" | Look at the number of visitors, and at **Security** for one address with many requests | Block the address in Cloudflare, or give `store-api` more processor |
| Break-in, leaked data, fake site | [Incident plan](incident-response.md), first page | CERT-In must know within 6 hours |
