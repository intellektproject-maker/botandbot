# Architecture

One web app, one API with a background worker, and one PostgreSQL database. It is a modular monolith: small enough for one person to run, with clear edges if a part ever has to move out.

```mermaid
flowchart LR
  B[Browser] --> W[store-web<br>Next.js]
  W -->|/api/v1 and /media| A[store-api<br>FastAPI]
  A --> D[(PostgreSQL)]
  A --> M[(Uploaded pictures)]
  K[Worker<br>same image as the API] --> D
  A <-->|orders, refunds, webhooks| R[Razorpay]
  A <-->|bookings, tracking| S[Shiprocket]
  K --> E[Resend or SMTP]
  A --> G[Gemini or Groq, optional]
  K --> N[n8n, optional]
  C[Nightly backup] --> D
  C --> P[(Private bucket)]
```

The browser talks only to the web app, which passes `/api/v1` and `/media` on to the API. Cookies therefore stay first-party, and the API needs no public address.

## Modules

| Module | Code | Owns |
| --- | --- | --- |
| Accounts and staff | `api/auth.py`, `api/account.py`, `security/core.py` | Sign-in, sessions, two-step sign-in, roles, audit log |
| Catalogue | `api/shop.py`, `services/catalog.py`, `services/search.py` | Products, variants, kits, categories, filters, search |
| Cart and checkout | `api/buying.py`, `services/carts.py`, `services/checkout.py`, `services/pricing.py` | Carts, coupons, GST, delivery charge, totals |
| Orders and stock | `services/orders.py`, `services/inventory.py` | Order states, stock holds, stock movements |
| Payments | `services/payments.py`, `integrations/razorpay_gateway.py` | Verification, webhooks, reconciliation, refunds |
| Delivery | `services/shipping.py`, `integrations/shipping.py` | Rates, bookings, tracking, returns |
| Invoices and quotations | `services/invoicing.py`, `services/quoting.py`, `services/numbers.py` | GST invoices, credit notes, PDFs, number series |
| Content and marketing | `api/admin_crud.py`, `services/picture_slots.py` | Pages, articles, banners, coupons, campaigns, design pictures |
| Assistant | `ai/` | Catalogue answers, project parts lists, drafts for staff |
| Messages | `services/notify.py`, `workers/jobs.py` | Email, website bell, WhatsApp, n8n |

The entity diagram and every table are in [database/schema.md](../database/schema.md). The API is in [api.md](api.md). Both are made from the code by `scripts/docs.py`.

## Decisions

| Decision | Why |
| --- | --- |
| PostgreSQL for data, search, queue and rate limits | One service to pay for, back up and watch. Redis is optional, and needed only when more than one API container runs. |
| Prices are stored with GST included | Indian shoppers compare final prices. The tax inside each line is worked out once, to the paisa. |
| A kit sells its parts | Each part has its own GST rate and stock. A kit is one line for the shopper and several for the invoice and the shelf. |
| Stock is held at checkout, not in the cart | Two people cannot buy the last piece, and a forgotten cart blocks nothing. A hold ends by itself. |
| An order becomes paid only after Razorpay confirms it | A message from the browser can be forged or lost. The API checks the signature, asks Razorpay, and compares the amount. A webhook and a check every five minutes cover closed windows. |
| Messages go through an outbox table | The order and its email are saved together. A failed send is tried again after 1, 5, 30, 120 and 720 minutes. |
| Server-side sessions in the database | A session can be ended at once. No token with rights sits in the browser's storage. |
| Email over HTTPS (Resend) as well as SMTP | Railway blocks SMTP below its Pro plan. |
| The assistant answers from the catalogue without any AI key | The shop works with no AI bill. With a key it writes better answers, but it still cannot change orders, prices or stock. |
| WebP pictures, made on demand | AVIF was a little smaller but about ten times slower to make on a small server, and the first visitor waited for it. |

## Settings

`backend/app/config.py` lists every environment variable with its default. A feature without its keys switches itself off and says so in the admin, under Launch checklist. In production the API refuses to start with a weak `SECRET_KEY`, a plain `http` address, a test double for Razorpay, or Razorpay keys without a webhook secret.
