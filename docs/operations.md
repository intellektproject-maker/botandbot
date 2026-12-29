# Operations

## Is it healthy?

| Check | Good answer |
| --- | --- |
| `https://<store>/healthz` | 200 from the web app |
| `/health/ready` on the API, inside the project | 200 when the database answers |
| Admin, **Payments and refunds**, **Messages from Razorpay** tab | No failed rows |
| Admin, **Audit log**, **Emails and messages** tab | Nothing stuck in "failed" |
| Railway, `store-backup` | Last run succeeded |

For an alert when the site is down, point a free monitor such as UptimeRobot at `/healthz` every five minutes. In Railway, turn on notifications for failed deploys and set a spending limit under **Workspace**, **Usage**.

Logs are in Railway under each service. They hold a request id, the address and the time. They never hold passwords, keys, card data or request contents. Every answer from the API carries its request id in the `X-Request-ID` header, so you can find the matching line.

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
| cleanup | 1 day | Deletes old sessions, tokens and guest carts |

Orders and messages are locked row by row, and each message has a one-time key. A second copy of the API therefore cancels nothing twice and sends nothing twice.

## Backups

| What | When | Where | Kept |
| --- | --- | --- | --- |
| Database | Every night, 2:00 AM India time | `store-backups`, `db-<date>-<time>.dump` | 30 days |
| Uploaded pictures | Every 6 hours, and when the API starts. The time of `uploads-last-run.txt` in the bucket shows the last run | `store-backups`, `uploads/` | For good |

You can lose at most one day of orders with this schedule. Razorpay keeps its own record of every payment. For less, run `store-backup` more often by changing its cron schedule.

### Restore the database

This replaces every order, product and customer with the ones from the backup.

**On Railway**

1. Take a fresh backup first: open `store-backup` and choose **Run now**.
2. Stop `store-api`, so that no new order arrives during the restore.
3. Set `CONFIRM=yes` on `store-backup`, and its start command to `store-backup restore 20270101-2030`, with the date from the bucket.
4. Run it, and read the log. It ends with "Restored".
5. Remove `CONFIRM` and the start command, and start `store-api` again.

**With Docker**

```
docker compose run --rm backup list
docker compose run --rm -e CONFIRM=yes backup restore 20270101-2030
docker compose restart api
```

### Restore uploaded pictures

In `store-api`: `python -m app.uploads_backup restore`. It copies only the files that are missing.

Practise a restore every three months, on your own computer or in a second Railway environment. A backup that nobody has restored is only a hope. The GitHub checks do it on test data with every change.

## When something fails

| Problem | First step | Then |
| --- | --- | --- |
| Site down after a release | Railway, **Deployments**, roll back | Read the failed build's log |
| Payments fail for everyone | Look at [Razorpay's status](https://status.razorpay.com) | Check the key mode and the webhook secret. Orders wait unpaid, and nothing is lost |
| Paid, but the order is unpaid | Admin, **Check with Razorpay now** | Look for a failed row under **Messages from Razorpay** |
| Courier booking fails | Read the message on the order | Book by hand with "I booked the courier myself" |
| Emails do not go out | Admin, **Emails and messages** | Check the Resend key and its daily limit. Messages go out by themselves later, for up to five tries |
| A key may have leaked | Make a new one at the provider and replace it in Railway | Delete the old one. For `SECRET_KEY`, everyone signs in again |
| A staff account may be taken over | Admin, **Staff and roles**, turn off "Can sign in" | Read the audit log for that person |
| Personal data may have leaked | Turn off the way in, keep the logs | Ask a lawyer about your duty to report it under Indian law |
