# Launch checklist

The same list, easier to tick off, is in the [shared document](https://claude.ai/artifact/JZ29Zc2yUkyah2hv3QdH17). The admin has its own live version under **Launch checklist**.

## 1. Products and business details

- [ ] Sign in and set up two-step sign-in. The admin stays closed until then. Print the recovery codes
- [ ] Copy `DATA_KEY` (store-api) and `BACKUP_KEY` (store-backup) from Railway into a password manager
- [ ] Add the real products with photos, weight, HSN code and GST rate, and their stock
- [ ] Take the five samples off sale, or remove them all with `python -m app.seed --remove-demo`, and turn off the preview notice in Settings
- [ ] Add the GSTIN. Without it, invoices are not valid tax invoices
- [ ] Accountant confirms HSN codes and GST rates
- [ ] A lawyer has read the seven policy pages. Approve them in the admin
- [ ] Country of origin, manufacturer and importer on every product
- [ ] Grievance officer named, and the names in the [incident plan](incident-response.md) filled in
- [ ] Delivery charges, free delivery limit and cash on delivery decided

## 2. Credentials

All of these go into the variables of `store-api`. Never into this repository, a chat or an email.

| Service | Names | Needed |
| --- | --- | --- |
| Razorpay | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Yes. All three together |
| Email | `RESEND_API_KEY`, `MAIL_FROM` (or `SMTP_*` on a host that allows it) | Yes |
| Own secrets | `SECRET_KEY`, `DATA_KEY`, and `BACKUP_KEY` on `store-backup` | Yes. Set on 30 December 2026 |
| Robot check | `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Recommended, free |
| Shiprocket | `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_TOKEN` | Recommended |
| Assistant | `AI_PROVIDER` with `GEMINI_API_KEY` or `GROQ_API_KEY` | Optional |
| Google sign-in | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Optional |
| WhatsApp | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and approved templates | Optional |

## 3. Test with Razorpay test keys, then live keys

The company's account runs through IDFC FIRST Bank: sign in at [idfcbank.razorpay.com](https://idfcbank.razorpay.com). Test keys work at once. Live keys can be made only after Razorpay approves the website under **Account & Settings**, **Business website details**.

- [ ] Paid order shows as paid, and its invoice opens
- [ ] Failed payment leaves the order unpaid, and the customer can try again
- [ ] Closed payment window does not mark the order paid
- [ ] Refund shows in the Razorpay dashboard
- [ ] Order email arrives
- [ ] One parcel booked and tracked
- [ ] The same with live keys: one small order with your own card, then its refund

## 4. Domain and launch

- [ ] botnbot.in connected through Cloudflare, with the firewall rules, as in [cloudflare.md](cloudflare.md)
- [ ] Webhook addresses changed to the new name
- [x] Domain verified in Resend (2 January 2027). Emails come from `orders@botnbot.in`, and answers go to the contact address in the settings
- [ ] Part 18 of the [security checklist](security.md) done
- [ ] An independent person has tried to break in
- [ ] `ALLOW_INDEXING=true` on `store-web`, then the sitemap at `/sitemap.xml` added in Google Search Console

## Monthly cost

Prices read on 28 and 29 December 2026.

| Service | Price | When |
| --- | --- | --- |
| [Railway](https://railway.com/pricing.md) | About $5 to $7 a month on top of the company site. This is an estimate from memory and storage use | Now |
| [Resend](https://resend.com/pricing.md) | Free up to 3,000 emails a month and 100 a day, then $20 a month | Above the limit |
| [Razorpay](https://razorpay.com/pricing) | 2% of each payment, plus 18% GST on the fee | On each sale |
| [Shiprocket](https://www.shiprocket.in/pricing/) | Free plan for a few orders a month, then from ₹199 a month, plus each parcel | On each parcel |
| [Gemini](https://ai.google.dev/gemini-api/docs/pricing) | Free tier, optional | Above the free tier |
| GitHub, certificate, Cloudflare | Free | |
