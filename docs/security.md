# Security checklist

## Built in

| Area | How it works | Proven by |
| --- | --- | --- |
| Passwords | Argon2id. A wrong email and a wrong password take the same time | `test_accounts.py` |
| Sessions | Random token in an `HttpOnly`, `Secure`, `SameSite` cookie. Only its hash is stored. Staff sessions end after 12 hours, customer sessions after 14 days | `test_accounts.py` |
| Two-step sign-in | Authenticator app, each code works once. Staff are asked to turn it on, but it is not forced | `test_accounts.py` |
| Forged requests | A token is checked on every change, except on signed webhooks | `test_accounts.py` |
| Staff rights | Checked on the server for every address, by permission and not by role name | `test_admin.py` |
| Audit log | Staff changes are recorded with name, time, and old and new values. The database refuses edits to it | `test_checkout.py`, `test_admin.py` |
| Prices | The browser sends products and quantities only. The API works out every amount | `browser_prices_are_ignored` |
| Payments | Signature check, then a direct question to Razorpay, then a comparison of order and amount. Webhooks are signed and counted once | `test_payments.py`, 20 cases |
| Card data | Typed only into Razorpay's own window. The store never sees or stores it | Design |
| Stock | Locked in the database. It cannot go below zero | `last_item_sells_once` |
| Other people's data | Orders, invoices and quotations need the owner's session, or the order's own secret token for guests | `test_accounts.py`, `test_fulfilment.py` |
| Uploads | Type read from the content and not from the name. Pictures are saved again, which removes hidden data. 12 MB limit | `test_pictures.py` |
| Written content | Cleaned to a short list of safe tags before saving | `test_admin.py` |
| Web page protection | Strict content security policy with a new code for each page, no framing, HTTPS only | Browser checks |
| Too many requests | Limits by address and account on sign-in, checkout, coupons, chat and forms | `test_accounts.py` |
| Assistant | Can read the public catalogue only. It has no way to change orders, prices or stock, and staff approve every draft | `test_ai.py` |
| Error messages | Never include code, queries or keys | `no_secret_reaches_a_response` |
| Packages | `npm audit` and `pip-audit` run on every change. Dependabot opens updates each week | GitHub checks |

## To do before launch

- [ ] Replace `SECRET_KEY` with your own: `openssl rand -hex 32`. The first value was made from the database password
- [ ] Turn on two-step sign-in for every staff account, and for the company's GitHub, Railway, Razorpay, Resend and domain accounts
- [ ] Give each person their own staff account with the smallest role that works
- [ ] Decide whether this repository should stay public. It holds no secrets, but it shows how the store works. To change it, open the repository's **Settings**, **General**, **Danger Zone**
- [ ] Protect the `main` branch on GitHub, so that the checks must pass first
- [ ] Use a separate Shiprocket API user, and a Resend key that can only send
- [ ] Restore one backup as practice
- [ ] Ask a professional to test the store before heavy advertising. The automatic tests are not a replacement

## Known limits

- `pip-audit` reports CVE-2026-137940 in Pillow. It is in a function that the store never calls, and had no fix on 29 December 2026. The check ignores this one number only. Remove the exception in `.github/workflows/ci.yml` when a fix is out.
- Uploaded files are not scanned for viruses. Only pictures, PDFs and spreadsheets are accepted, and nothing is ever run.

## Report a problem

Write to the address on the contact page. Please do not open a public GitHub issue for a security problem.
