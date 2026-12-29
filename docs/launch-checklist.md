# Launch checklist

The same list, easier to tick off, is in the [shared document](https://claude.ai/artifact/JZ29Zc2yUkyah2hv3QdH17). The admin has its own live version under **Launch checklist**.

## 1. Products and business details

- [ ] Sign in with the one-time link and turn on two-step sign-in
- [ ] Add the real products with photos, weight, HSN code and GST rate, and their stock
- [ ] Take the five samples off sale, or remove them all with `python -m app.seed --remove-demo`, and turn off the preview notice in Settings
- [ ] Add the GSTIN. Without it, invoices are not valid tax invoices
- [ ] Accountant confirms HSN codes and GST rates
- [ ] Policy pages read and approved
- [ ] Grievance officer named
- [ ] Delivery charges, free delivery limit and cash on delivery decided

## 2. Credentials

All of these go into the variables of `store-api`. Never into this repository, a chat or an email.

| Service | Names | Needed |
| --- | --- | --- |
| Razorpay | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Yes. All three together |
| Email | `RESEND_API_KEY`, `MAIL_FROM` (or `SMTP_*` on a host that allows it) | Yes |
| Own secret | `SECRET_KEY` | Yes |
| Shiprocket | `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_TOKEN` | Recommended |
| Assistant | `AI_PROVIDER` with `GEMINI_API_KEY` or `GROQ_API_KEY` | Optional |
| Google sign-in | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Optional |
| WhatsApp | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and approved templates | Optional |
| n8n | `N8N_WEBHOOK_URL`, `N8N_WEBHOOK_SECRET` | Optional |

## 3. Test with Razorpay test keys, then live keys

- [ ] Paid order shows as paid, and its invoice opens
- [ ] Failed payment leaves the order unpaid, and the customer can try again
- [ ] Closed payment window does not mark the order paid
- [ ] Refund shows in the Razorpay dashboard
- [ ] Order email arrives
- [ ] One parcel booked and tracked
- [ ] The same with live keys: one small order with your own card, then its refund

## 4. Domain and launch

- [ ] botandbot.in connected, as in [deployment.md](deployment.md)
- [ ] Webhook addresses changed to the new name
- [ ] Domain verified in Resend
- [ ] Security list in [security.md](security.md) done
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
