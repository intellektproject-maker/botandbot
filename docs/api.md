# API

Made from the running code by `scripts/docs.py`: 203 operations. Do not edit by hand.

- **Address:** `/api/v1` on the store's own domain. The website passes these calls to the backend, so there is no second public address and no CORS to set up.
- **Sign-in:** a session cookie that scripts cannot read (`HttpOnly`, `Secure`, `SameSite=Lax`). There are no API keys for customers or staff.
- **Changes:** every POST, PUT, PATCH and DELETE needs the `X-CSRF-Token` header. Get its value from `GET /api/v1/auth/csrf`. Webhooks are the exception: they are checked by signature.
- **Placing an order** also needs an `Idempotency-Key` header, so a double click cannot make two orders.
- **Guests** read their own order with the `X-Order-Token` header. The token is shown once, when the order is placed.
- **Errors** always look like `{"error": {"code": "...", "message": "...", "details": ...}}`. The message is written for the customer.
- **Live reference:** in development, open `http://localhost:8000/docs`. It is off in production.

## Account

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/addresses` | Addresses |
| POST | `/api/v1/addresses` | Add Address |
| DELETE | `/api/v1/addresses/{address_id}` | Delete Address |
| PUT | `/api/v1/addresses/{address_id}` | Edit Address |
| GET | `/api/v1/loyalty` | Loyalty |
| GET | `/api/v1/notifications` | Notifications |
| POST | `/api/v1/notifications/read` | Mark Read |
| GET | `/api/v1/privacy/consents` | Consents |
| POST | `/api/v1/privacy/erase` | Erase |
| POST | `/api/v1/privacy/export` | The password is asked for again, because this one file holds everything. |

## Ai

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/ai/bom.pdf` | Bom Pdf |
| POST | `/api/v1/ai/chat` | Chat |
| POST | `/api/v1/ai/compatibility` | The same rule-based checks as the Project Builder, for a kit that the shopper is changing. |
| POST | `/api/v1/ai/project` | Build Project |
| GET | `/api/v1/ai/replacements/{variant_id}` | Replacements |
| GET | `/api/v1/ai/saved-projects` | Saved |
| POST | `/api/v1/ai/saved-projects` | Save Project |
| DELETE | `/api/v1/ai/saved-projects/{project_id}` | Delete Project |

## Auth

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/auth/2fa/disable` | Totp Disable |
| POST | `/api/v1/auth/2fa/enable` | Totp Enable |
| POST | `/api/v1/auth/2fa/recovery-codes` | Fresh Recovery Codes |
| POST | `/api/v1/auth/2fa/setup` | Totp Setup |
| POST | `/api/v1/auth/change-password` | Change Password |
| GET | `/api/v1/auth/csrf` | Csrf |
| POST | `/api/v1/auth/email` | The address changes only after someone opens the link that we send to the new one. |
| POST | `/api/v1/auth/email/confirm` | Confirm Email |
| POST | `/api/v1/auth/forgot-password` | Always the same answer, so this cannot be used to find out who has an account. |
| GET | `/api/v1/auth/google/callback` | Google Callback |
| GET | `/api/v1/auth/google/start` | `agree` says that the visitor ticked the terms and age boxes on the sign-up page. Without it, only existing accounts can sign in. |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/logout` | Logout |
| GET | `/api/v1/auth/me` | Me |
| POST | `/api/v1/auth/phone/confirm` | Confirm Phone |
| POST | `/api/v1/auth/phone/send` | Send Phone Code |
| PUT | `/api/v1/auth/preferences` | Preferences |
| PUT | `/api/v1/auth/profile` | Profile |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/reset-password` | Reset |
| GET | `/api/v1/auth/sessions` | Sessions |
| DELETE | `/api/v1/auth/sessions/{session_id}` | End Session |
| POST | `/api/v1/auth/verify-email` | Verify Email |
| POST | `/api/v1/auth/verify-email/resend` | Resend |

## Cart

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/cart` | Get Cart |
| POST | `/api/v1/cart/bulk` | Adds what it can and reports the rest, for projects and BOM uploads. |
| DELETE | `/api/v1/cart/coupon` | Drop Coupon |
| PUT | `/api/v1/cart/coupon` | Set Coupon |
| POST | `/api/v1/cart/items` | Add Item |
| DELETE | `/api/v1/cart/items/{item_id}` | Remove Item |
| PATCH | `/api/v1/cart/items/{item_id}` | Update Item |

## Catalogue

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/bom/match` | BOM tool: one part per line, with an optional quantity such as "10 x HC-SR04" or "HC-SR04, 10". |
| GET | `/api/v1/brands` | Brands |
| GET | `/api/v1/categories` | Categories |
| GET | `/api/v1/categories/{slug}` | Category |
| GET | `/api/v1/collections/{slug}` | Collection |
| GET | `/api/v1/faqs` | Faqs |
| GET | `/api/v1/feeds/google-merchant.xml` | Google Merchant Center product feed. Products without a photo are left out, because Google rejects them. |
| GET | `/api/v1/home` | The most expensive answer of the store, and the same for everyone. Kept for ten seconds, so that a rush does not work it out again and again. |
| POST | `/api/v1/newsletter` | Asks the owner of the address first. Nobody can sign up someone else. |
| POST | `/api/v1/newsletter/confirm` | Confirm Newsletter |
| GET | `/api/v1/newsletter/unsubscribe` | Unsubscribe |
| GET | `/api/v1/pages/{slug}` | Page Content |
| GET | `/api/v1/posts` | Posts |
| GET | `/api/v1/posts/{slug}` | Post |
| GET | `/api/v1/products` | List Products |
| GET | `/api/v1/products/by-ids` | Recently viewed and comparison lists, which live in the browser. |
| GET | `/api/v1/products/compare` | Compare |
| GET | `/api/v1/products/{slug}` | Product |
| POST | `/api/v1/products/{slug}/explain` | Explain |
| GET | `/api/v1/products/{slug}/questions` | Questions |
| POST | `/api/v1/products/{slug}/questions` | Ask |
| GET | `/api/v1/products/{slug}/reviews` | Reviews |
| POST | `/api/v1/products/{slug}/reviews` | Add Review |
| GET | `/api/v1/projects` | List Projects |
| GET | `/api/v1/projects/{slug}` | Project |
| GET | `/api/v1/search` | List Products |
| GET | `/api/v1/search/suggest` | Suggest |
| POST | `/api/v1/shipping/check` | Pin Check |
| GET | `/api/v1/sitemap` | Sitemap |
| POST | `/api/v1/stock-alerts` | Stock Alert |
| GET | `/api/v1/store` | Everything the page shell needs in one request: branding, navigation, announcements. |
| POST | `/api/v1/uploads/review-image` | Review Image |
| GET | `/api/v1/wishlist` | Wishlist |
| DELETE | `/api/v1/wishlist/{product_id}` | Unwish |
| PUT | `/api/v1/wishlist/{product_id}` | Wish |

## Checkout

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/checkout` | Place Order |
| POST | `/api/v1/checkout/quote` | Quote |

## Invoices

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/credit-notes/{note_id}` | My Credit Note |
| GET | `/api/v1/invoices` | My Invoices |
| GET | `/api/v1/orders/{number}/invoice` | Order Invoice |

## Orders

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/orders` | My Orders |
| POST | `/api/v1/orders/track` | Guest tracking by order number and email. Shows progress only, never the address or the bill. |
| GET | `/api/v1/orders/{number}` | Get Order |
| POST | `/api/v1/orders/{number}/cancel` | Cancel Order |

## Payments

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/payments/{number}/start` | Retry Payment |
| POST | `/api/v1/payments/{number}/verify` | Verify Payment |

## Quotations

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/quotations` | My Quotations |
| POST | `/api/v1/quotations` | Request Quotation |
| GET | `/api/v1/quotations/{number}` | Get Quotation |
| POST | `/api/v1/quotations/{number}/accept` | Accept Quotation |
| GET | `/api/v1/quotations/{number}/pdf` | Quotation Pdf |
| POST | `/api/v1/quotations/{number}/purchase-order` | Upload Purchase Order |

## Returns

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/orders/{number}/return` | Return Order |

## Support

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/support/tickets` | My Tickets |
| POST | `/api/v1/support/tickets` | Open Ticket |
| POST | `/api/v1/support/tickets/{ticket_id}/reply` | Reply Ticket |

## Webhooks

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/webhooks/razorpay` | Razorpay Webhook |
| POST | `/api/v1/webhooks/shipping` | Shiprocket posts here with our token in x-api-key. Its docs ask that the URL not contain the word shiprocket. |

## Admin

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/admin/ai/drafts` | Drafts List |
| POST | `/api/v1/admin/ai/drafts` | Make Draft |
| PUT | `/api/v1/admin/ai/drafts/{draft_id}` | Only approval by someone who may edit that thing puts the text live. Prices and stock are never part of a draft. |
| GET | `/api/v1/admin/ai/insights` | Counted from our own data. No AI involved, so nothing here can be made up. |
| GET | `/api/v1/admin/audit-logs` | Audit Logs |
| GET | `/api/v1/admin/campaigns` | Campaigns |
| POST | `/api/v1/admin/campaigns` | Add Campaign |
| GET | `/api/v1/admin/campaigns/audience/{kind}` | Audience Size |
| POST | `/api/v1/admin/campaigns/{campaign_id}/send` | Send Campaign |
| GET | `/api/v1/admin/credit-notes` | Credit Notes |
| GET | `/api/v1/admin/credit-notes/{note_id}/pdf` | Credit Pdf |
| GET | `/api/v1/admin/customers` | Customers |
| PUT | `/api/v1/admin/customers/{user_id}/active` | Set Active |
| GET | `/api/v1/admin/customers/{user_id}/data` | For a privacy request that arrives by email or phone. The customer can also download this alone. |
| POST | `/api/v1/admin/customers/{user_id}/erase` | Customer Erase |
| GET | `/api/v1/admin/dashboard` | Dashboard |
| GET | `/api/v1/admin/inventory` | Stock |
| POST | `/api/v1/admin/inventory/adjust` | Adjust |
| GET | `/api/v1/admin/inventory/movements` | Movements |
| POST | `/api/v1/admin/inventory/transfer` | Transfer |
| GET | `/api/v1/admin/invoices` | Invoices |
| POST | `/api/v1/admin/knowledge/pdf` | Reads the text of a datasheet or manual so staff can review it before approving it for the assistant. |
| GET | `/api/v1/admin/notifications` | Notification Log |
| GET | `/api/v1/admin/orders` | List Orders |
| GET | `/api/v1/admin/orders/{number}` | Order Detail |
| POST | `/api/v1/admin/orders/{number}/cancel` | Cancel |
| GET | `/api/v1/admin/orders/{number}/invoice` | Admin Invoice |
| POST | `/api/v1/admin/orders/{number}/notes` | Add Note |
| POST | `/api/v1/admin/orders/{number}/offline-payment` | Offline Payment |
| GET | `/api/v1/admin/orders/{number}/packing-slip` | Packing Slip |
| POST | `/api/v1/admin/orders/{number}/refund` | Refund |
| POST | `/api/v1/admin/orders/{number}/resolve-attention` | Resolve |
| POST | `/api/v1/admin/orders/{number}/ship` | Ship |
| POST | `/api/v1/admin/orders/{number}/status` | Set Status |
| GET | `/api/v1/admin/payment-events` | Payment Events |
| GET | `/api/v1/admin/payments` | List Payments |
| POST | `/api/v1/admin/payments/reconcile` | Reconcile |
| GET | `/api/v1/admin/pictures` | Slots |
| POST | `/api/v1/admin/pictures/products` | Product Photo |
| PUT | `/api/v1/admin/pictures/{key}` | Place |
| GET | `/api/v1/admin/products` | Products |
| POST | `/api/v1/admin/products` | Create Product |
| POST | `/api/v1/admin/products/import` | Two steps: a dry run that lists every change and problem, then the same file with apply=true. The columns are in GET /admin/products/sheet. |
| GET | `/api/v1/admin/products/sheet` | The Excel form for new products, or with filled=true every product and its present values, ready to change and import. |
| DELETE | `/api/v1/admin/products/{product_id}` | Archive Product |
| GET | `/api/v1/admin/products/{product_id}` | Get Product |
| PUT | `/api/v1/admin/products/{product_id}` | Update Product |
| GET | `/api/v1/admin/products/{product_id}/label.pdf` | Barcode Label |
| GET | `/api/v1/admin/projects/{template_id}/parts` | Template Parts |
| PUT | `/api/v1/admin/projects/{template_id}/parts` | Save Parts |
| GET | `/api/v1/admin/purchase-orders` | Purchase Orders |
| POST | `/api/v1/admin/purchase-orders` | Create Po |
| POST | `/api/v1/admin/purchase-orders/{po_id}/{action}` | Po Action |
| GET | `/api/v1/admin/questions` | Questions |
| PUT | `/api/v1/admin/questions/{question_id}` | Answer |
| GET | `/api/v1/admin/quotations` | Quotations |
| PUT | `/api/v1/admin/quotations/{quote_id}` | Price Quote |
| POST | `/api/v1/admin/quotations/{quote_id}/decline` | Decline Quote |
| GET | `/api/v1/admin/quotations/{quote_id}/pdf` | Quote Pdf |
| GET | `/api/v1/admin/quotations/{quote_id}/po` | Quote Po |
| GET | `/api/v1/admin/r` | Index |
| GET | `/api/v1/admin/r/{name}` | List Rows |
| POST | `/api/v1/admin/r/{name}` | Create |
| GET | `/api/v1/admin/r/{name}/meta` | Meta |
| DELETE | `/api/v1/admin/r/{name}/{row_id}` | Delete |
| GET | `/api/v1/admin/r/{name}/{row_id}` | Get Row |
| PUT | `/api/v1/admin/r/{name}/{row_id}` | Update |
| GET | `/api/v1/admin/refs/{name}` | Names for pickers. Any staff member may read these, because many modules point at them. |
| GET | `/api/v1/admin/refunds` | List Refunds |
| GET | `/api/v1/admin/reports` | Report List |
| GET | `/api/v1/admin/reports/{name}` | Run Report |
| GET | `/api/v1/admin/returns` | Returns |
| POST | `/api/v1/admin/returns/{return_id}/decide` | Decide |
| POST | `/api/v1/admin/returns/{return_id}/pickup` | Pickup |
| POST | `/api/v1/admin/returns/{return_id}/receive` | Receive |
| GET | `/api/v1/admin/reviews` | Reviews |
| PUT | `/api/v1/admin/reviews/{review_id}` | Moderate |
| POST | `/api/v1/admin/roles` | Save Role |
| PUT | `/api/v1/admin/roles/{role_id}` | Save Role |
| GET | `/api/v1/admin/security` | Security Log |
| POST | `/api/v1/admin/security/sign-out-everyone` | For an incident: ends every session, of customers and staff, including this one. |
| GET | `/api/v1/admin/settings` | Settings |
| PUT | `/api/v1/admin/settings/{group}` | Save Settings |
| GET | `/api/v1/admin/setup` | What still needs doing before launch. Says whether a key is present, never what it is. |
| GET | `/api/v1/admin/shipments` | Shipments |
| POST | `/api/v1/admin/shipments/{shipment_id}/cancel` | Cancel Shipment |
| POST | `/api/v1/admin/shipments/{shipment_id}/ndr` | Ndr |
| POST | `/api/v1/admin/shipments/{shipment_id}/refresh` | Refresh |
| POST | `/api/v1/admin/shipments/{shipment_id}/track` | For parcels booked outside an integrated carrier. Integrated shipments take their status from the carrier only. |
| GET | `/api/v1/admin/staff` | Staff |
| POST | `/api/v1/admin/staff` | Add Staff |
| PUT | `/api/v1/admin/staff/{user_id}` | Edit Staff |
| GET | `/api/v1/admin/tickets` | Tickets |
| POST | `/api/v1/admin/tickets/{ticket_id}` | Reply |
| POST | `/api/v1/admin/uploads/{kind}` | Upload |
| GET | `/api/v1/admin/variants` | Picker used by kits, purchase orders, quotations, stock and promotions. |

