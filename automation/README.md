# Automation with n8n (optional)

The store does everything it needs by itself. Use [n8n](https://n8n.io) only if you want to connect it to other tools without code, such as a chat message for each new order.

`order-alerts.json` receives order events from the store, checks that they really come from the store, and sends a short message to your team's chat. It writes for new orders, failed payments, failed deliveries, cancellations and return requests.

## Try it on your computer

1. In Google Chat or Slack, make an **incoming webhook** for a room and copy its address.
2. Add these lines to `.env`:

```
N8N_WEBHOOK_URL=http://n8n:5678/webhook/botandbot-orders
N8N_WEBHOOK_SECRET=        # any long random text: openssl rand -hex 32
ALERT_WEBHOOK_URL=         # the address from step 1
```

3. Start n8n and load the workflow:

```
docker compose --profile automation up -d
docker compose exec n8n n8n import:workflow --input=/automation/order-alerts.json
docker compose exec n8n n8n publish:workflow --id=botandbotOrders1
docker compose restart n8n
```

4. Place an order in the store. The message arrives within a few seconds. You can see and change the workflow at http://localhost:5678.

## What the store sends

One `POST` for each event, signed with your secret in the `X-Store-Signature` header (HMAC-SHA256 of the exact body, in hex):

```json
{"event": "order_confirmed", "order": "BB-270105-4F2A1C", "status": "confirmed", "payment_status": "paid", "total": "1499.00", "id": 731, "at": "2027-01-05T09:12:44+00:00"}
```

Events: `order_confirmed`, `payment_failed`, `shipped`, `out_for_delivery`, `delivered`, `delivery_failed`, `cancelled`, `return_requested`, `return_status`, and `refund_` with the refund's state.

No name, phone number, address or email leaves the store this way. If n8n is down, the store tries again up to five times over about 14 hours. The same event always has the same `id`, so a workflow that must act only once can remember it.

## Rules

- n8n may tell people things. It must not change orders, prices or stock. Those belong in the admin, where rights are checked and the audit log keeps a record.
- On a public server, put n8n behind its own login and HTTPS, and never open port 5678 to the internet.
