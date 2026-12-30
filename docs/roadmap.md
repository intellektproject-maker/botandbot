# Roadmap

## Done

| Phase | Finished |
| --- | --- |
| 1. Foundation | Repository, database, accounts, roles, catalogue, search, admin |
| 2. Buying | Cart, coupons, GST, checkout, stock holds, Razorpay, cash on delivery |
| 3. Fulfilment | Parcels, tracking, returns, refunds, invoices, credit notes, purchase orders |
| 4. Business buyers | Quotations, price tiers, GST invoices for companies, upload of a parts list |
| 5. Assistant | Catalogue answers, project parts lists, compatibility checks, drafts for staff |
| 6. Growth | Reviews, points, campaigns, articles, projects, reports |
| 7. Launch work | New design, speed, accessibility, containers, checks, Railway, backups, guides |

## Needs the owner

Keys, GSTIN, real products, domain. See the [launch checklist](launch-checklist.md).

## Good next steps after launch

Decide with real numbers from the first two months, not before.

1. **First month:** read the searches that found nothing (admin, AI tools, Insights) and add those products or synonyms.
2. **Delivery promise:** show dates from Shiprocket on product pages, once enough parcels have gone out to trust them.
3. **Tamil and Hindi product text:** the menus are ready. Product names and descriptions still need a person to translate them.
4. **Meaning-based search:** PostgreSQL text search with synonyms is enough for a few thousand products. Add `pgvector` if shoppers search by task, such as "measure water level".
5. **Second warehouse:** the tables and screens support it. Rules for splitting an order between warehouses do not exist yet.
6. **Marketplace feeds:** the Google Merchant Center feed is ready at `/api/v1/feeds/google-merchant.xml` and needs only a Merchant Center account. Amazon and Flipkart come after it.
