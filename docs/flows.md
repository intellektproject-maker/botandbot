# Flows and sitemap

## Sitemap

```mermaid
flowchart TD
  H[Home] --> C[Categories] --> L[Category: filters, sort] --> P[Product]
  H --> S[Search] --> P
  H --> K[Kits] --> P
  H --> J[Projects] --> JB[Project: parts list] --> CART
  H --> O[Offers, new arrivals, best sellers, brands] --> P
  H --> A[Assistant and project builder] --> CART
  H --> BOM[Upload a parts list] --> CART
  H --> Q[Bulk orders and quotations]
  H --> G[Guides, FAQ, policies, contact]
  P --> CART[Cart] --> CH[Checkout] --> OR[Order placed] --> T[Track order]
  H --> AC[Account] --> AC1[Orders, invoices, returns, addresses, wishlist, rewards, projects, quotations, support, security]
```

| Part | Addresses |
| --- | --- |
| Shop | `/`, `/categories`, `/category/…`, `/products`, `/products/…`, `/kits`, `/brands`, `/offers`, `/new-arrivals`, `/best-sellers`, `/search`, `/compare`, `/wishlist` |
| Build and learn | `/projects`, `/projects/…`, `/project-builder`, `/assistant`, `/bom`, `/guides`, `/guides/…` |
| Buy | `/cart`, `/checkout`, `/order/…`, `/track`, `/request-quote`, `/bulk-orders`, `/quotations/…` |
| Account | `/login`, `/register`, `/account` and its pages |
| Help | `/support`, `/contact`, `/faq`, and the policy pages at `/about`, `/shipping-policy` and so on |
| Admin | `/admin`: dashboard, sales, catalogue, stock, customers, marketing, content, manage |

## Purchase

```mermaid
sequenceDiagram
  actor C as Customer
  participant W as Store
  participant A as API
  participant R as Razorpay
  C->>W: Cart, address, delivery, payment method
  W->>A: Place order (with a one-time key)
  A->>A: Work out prices, GST and delivery again. Hold the stock
  A->>R: Create a Razorpay order for that amount
  A-->>W: Order number and Razorpay order
  W->>R: Open the payment window
  C->>R: Pays
  R-->>W: Payment id and signature
  W->>A: Please verify
  A->>A: Check the signature
  A->>R: Fetch the payment
  A->>A: Same order, same amount, captured: mark paid, take stock, make invoice
  R->>A: Webhook with the same news. Counted once
  A-->>C: Email with the order and the tracking link
```

- The order total in the browser is only for show. If it changed since the customer saw it, the API stops the order and shows the new total.
- A double click, a refresh or a slow network makes one order, because of the one-time key.
- When a payment fails, the same order can be paid again while its stock is held. After that it is cancelled and the stock goes back.
- Cash on delivery skips Razorpay. It has a limit, a fee and excluded areas, all set in the admin.

## Payment states

```mermaid
stateDiagram-v2
  [*] --> created
  created --> authorized: bank approved
  authorized --> captured: API captures it
  created --> captured
  created --> failed
  failed --> created: customer tries again
  captured --> refunded: full refund, credit note
```

A payment that needs a person never settles itself. A wrong amount, a second payment for one order, or a payment that arrives after the order was cancelled puts a yellow box on the order, and staff decide.

## Orders and delivery

```mermaid
stateDiagram-v2
  [*] --> pending_payment
  pending_payment --> payment_confirmed: Razorpay confirms
  pending_payment --> confirmed: cash on delivery
  payment_confirmed --> confirmed
  pending_payment --> cancelled: hold ran out
  confirmed --> processing --> packed --> ready --> shipped
  packed --> shipped
  shipped --> in_transit --> out_for_delivery --> delivered
  out_for_delivery --> in_transit: failed attempt
  in_transit --> returned: could not deliver
  delivered --> return_requested --> return_approved --> returned
  returned --> refund_initiated --> refunded
```

1. Staff open the order, print the packing slip, pack, and enter the weight and box size.
2. **With Shiprocket:** the API books the courier and gets the tracking number and label. News arrives by webhook, and the worker asks every 30 minutes as well.
3. **With your own courier:** staff type the courier and tracking number, and update the status by hand.
4. The customer gets an email at each step and can follow the parcel at `/track`.

The store shows a delivery estimate only from Shiprocket or from a rule set in the admin. Without either, it shows none.

## Return

1. The customer asks from the order page, within the return window set in the admin.
2. Staff approve or reject, and arrange the pickup.
3. When the parcel is back, staff check it. Good items go back into stock, damaged ones do not.
4. Staff start the refund. The credit note is made at the same time.

## Admin work

```mermaid
flowchart LR
  D[Dashboard: what needs you] --> O1[Orders to pack] --> O2[Send the parcel]
  D --> X[Orders that need a decision] --> X1[Settle, mark as dealt with]
  D --> R1[Returns] --> R2[Check items] --> R3[Refund]
  D --> L[Low stock] --> PO[Purchase order] --> RS[Add to stock]
  D --> RV[Reviews, questions, tickets] --> RP[Answer or publish]
  D --> QT[Quotations] --> QP[Price and send] --> QO[Customer approves: order]
```

Each button checks the person's role on the server. The audit log keeps who did what, and when.
