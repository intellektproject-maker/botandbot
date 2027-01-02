# Security checklist

Every point of the owner's security and compliance brief of 30 December 2026, what was built for it, and the test that proves it. The attacks and their results are in the [security test report](security-tests.md).

**State:** built means finished and tested with stand-ins. Owner means that a person has to do it, because it needs an account, a decision or a signature. The store must not open for real orders until section 18 is ticked.

## 1. Encrypted connections and safe pages

| Control | Proof | State |
| --- | --- | --- |
| HTTPS only, with a one-year HSTS header for the name and its subdomains | `a complaint gets a number, and pages carry the protective headers` in `e2e/security.spec.ts` | Built |
| Content security policy with a new code for each page. No script runs without it. No other site can frame the store | same | Built |
| `nosniff`, `X-Frame-Options`, referrer, permissions and opener policies on pages, API answers and small files | same, and ZAP | Built |
| Cookies are `HttpOnly`, `Secure` and `SameSite` | `test_accounts.py` | Built |

Known limit: styles may be written inline, because the animation library needs it. ZAP reports this as a medium point. Scripts are strict, which is what stops code injection.

## 2. Passwords, sessions and two-step sign-in

| Control | Proof | State |
| --- | --- | --- |
| Argon2id. A wrong email and a wrong password take the same time and give the same answer | `test_accounts.py` | Built |
| Passwords from known leaks are refused. Only five characters of a fingerprint leave the server | `leaked_passwords_are_refused` | Built |
| Sessions are random, stored only as a hash, and end at a password change. Staff: 12 hours at most, and 120 minutes without use | `an_idle_staff_session_ends` | Built |
| Email check, and reset links that work once and end after a short time | `reset_links_expire_and_are_forgotten_after_sending` | Built |
| Mobile number check by WhatsApp code | `phone_codes` | Built. Owner: WhatsApp account and an approved message |
| Staff cannot open the admin without an authenticator app. Ten recovery codes, each works once | `staff_cannot_open_the_admin_without_two_steps`, `a_recovery_code_works_once` | Built. Production refuses to start without it |

## 3 and 4. Rights, and other people's data

| Control | Proof | State |
| --- | --- | --- |
| Six roles and your own. The server checks the permission at every address | `each_role_is_refused_everything_outside_its_powers` tries every admin address as every role | Built |
| No admin address can be added without a permission | `every_admin_route_names_a_permission_or_checks_inside` | Built |
| Orders, addresses, invoices, returns, tickets, projects and quotations open only for their owner, or with the order's own secret link | `nobody_reaches_another_customers_things`, `an_order_link_cannot_be_guessed` | Built |

## 5 and 6. Attacks through input and files

| Attack | Defence | Proof |
| --- | --- | --- |
| SQL injection | Every value is a parameter | `injection_is_only_text` |
| Script injection | Text is shown as text. Written pages are cleaned to a short list of tags. Strict script policy | `what_shoppers_write_stays_text`, `scripts_are_removed_from_what_staff_publish` |
| Forged requests | Token and origin check on every change | `test_accounts.py` |
| Server-side requests | The server never opens an address that a visitor gives | `the_server_never_fetches_an_address_a_visitor_gives` |
| Command injection, unsafe loading | The code starts no commands and loads no Python objects from outside | bandit |
| Extra fields | Unknown fields are ignored, so nobody can make themselves staff | `extra_fields_cannot_raise_anyones_powers` |
| Pictures | Type read from the content, saved again without hidden data, 12 MB limit | `uploads_are_checked_and_rebuilt` |
| PDF and Excel | Active PDFs and workbooks that unpack to fill the memory are refused | `active_pdf_files_are_refused`, `a_workbook_that_unpacks_to_fill_the_memory_is_refused` |

Known limit: files are not scanned for viruses. Only pictures, PDFs and spreadsheets are accepted, and nothing is ever run.

## 7. Limits

Every public address that changes something has a limit per visitor, and `every_public_write_has_a_limit` fails when a new one has none. Examples: sign-in 20 tries in 15 minutes per visitor and 10 per account, registration 10 an hour, checkout 20 in 10 minutes, coupons 30 in 10 minutes, password reset 5 an hour per account. All together: 900 requests a minute per visitor, and 150 changes. An IPv6 connection (a whole /64) counts as one visitor. The address comes from the hosting, never from the client: `proxy.test.ts` and `one_ipv6_connection_counts_as_one_visitor`.

A waiting line lets only 20 requests run at once, so a rush makes the store slower and not dead (`test_load.py`). The free robot check of Cloudflare Turnstile is built in for registration, password reset, support and quotations. Owner: two keys.

## 8. Secrets

Keys live only in the variables of the host. `production_refuses_unsafe_settings` proves that the store does not start with a weak or missing key, `secrets_stay_out_of_answers_and_logs` that none is shown. GitHub checks every version of every file for keys on each push (gitleaks).

## 9. Razorpay

| Control | Proof |
| --- | --- |
| The server makes the order and works out the amount. A price from the browser is ignored | `prices_from_the_browser_are_ignored` |
| Signature check, then a direct question to Razorpay, then a comparison of order and amount | `test_payments.py` |
| Webhooks are signed and counted once. Double clicks and repeats create one order and one payment | `test_payments.py` |
| Refunds only by staff with the right to, never more than was paid, confirmed by Razorpay | `test_payments.py` |
| Card numbers and CVV are typed into Razorpay's window and never reach the store | Design |

Owner: a Razorpay account. **All of this is tested with a stand-in, not with Razorpay itself.** Repeat part 3 of the [launch checklist](launch-checklist.md) with test keys, then live keys.

## 10. Stored data and backups

| Control | Proof | State |
| --- | --- | --- |
| Phone numbers, addresses, two-step secrets, invoices and other private files are encrypted with `DATA_KEY` | `personal_details_are_unreadable_in_the_database`, `private_files_are_encrypted_on_disk` | Built |
| The key can be replaced without losing data | `the_key_can_be_replaced` | Built |
| Staff actions are recorded with old and new values. The database refuses to change the record | `test_admin.py` | Built |
| Nightly backups are encrypted with `BACKUP_KEY`. Without the key, the backup refuses to run | The **images** job: save, wrong key, restore | Built |
| Every new backup is fetched from the bucket, decrypted and put back into an empty database as a test | The **images** job, and `checks/restore.txt` in the bucket | Built |
| A night without a backup, or with one that cannot be put back, is reported to the owner | `a_night_without_a_backup_is_reported_once` | Built |

Names and email addresses are not encrypted, because search, sign-in and messages need them. They are behind the staff rights above.

**Owner: copy `DATA_KEY` and `BACKUP_KEY` from Railway into a password manager.** If they are lost, nobody can read the data again.

## 11. Cloudflare

The store is ready for it: right visitor address, a lock that closes the direct address, and the robot check. Owner: connect the domain, as in [cloudflare.md](cloudflare.md). It takes about 30 minutes and costs nothing.

## 12. Logs, alerts and incidents

| Control | Proof |
| --- | --- |
| Security log: failed sign-ins, blocked requests, forged payment messages, changes of access. Shown in the admin under **Security**, kept 400 days | `attacks_leave_a_trace_and_reach_the_owner` |
| Access log kept 400 days in the private bucket, one encrypted file a day | `logs_are_archived_encrypted` |
| Email to staff when something looks like an attack, or when access changes | same |
| [Incident plan](incident-response.md) with CERT-In (6 hours) and Data Protection Board (72 hours) steps | Owner: name the contact person |

## 13. Privacy (DPDP Act 2023, Rules 2025)

Built: notice, separate consents that can be taken back, a record of each consent that cannot be changed, data copy, correction, deletion, time limits and a request list for staff. See [privacy.md](privacy.md). Owner: a lawyer reads the notice.

## 14 and 15. Legal pages, consumer rules and GST

| Rule | In the store | State |
| --- | --- | --- |
| Seven pages: terms, privacy, shipping, returns and refunds, cancellation, warranty, grievance. Contact page | `the_legal_pages_exist_and_say_who_sells` | Drafts. Owner: lawyer, then **approve** in the admin |
| Legal name, address and contact of the seller, name of the grievance officer | Footer, contact and legal pages | Owner: officer's name |
| Complaint number at once, answer in 48 hours, solution in a month | `complaints_have_a_number_and_a_clock` | Built, with reminders |
| Total price with all charges before paying, tick box that is empty at first, no fee added late | `checkout does not go on without agreement` | Built |
| Country of origin, manufacturer, importer, net quantity, MRP. Filter and sorting by origin | `country_of_origin_can_be_filtered_and_sorted` | Built. Owner: fill them in for each product |
| Tax invoices and credit notes: number series, HSN, CGST and SGST or IGST, place of supply | `test_fulfilment.py` | Built. Owner: GSTIN and an accountant's check |

## 16. Tests

OWASP ZAP, Schemathesis, 78 attack tests, bandit, pip-audit, npm audit, gitleaks and Trivy: see the [report](security-tests.md). They run on our own copies only. Owner: an independent test before heavy advertising.

## 17. Nothing fake in production

Production refuses the payment stand-in, a weak key, HTTP addresses and staff without two-step sign-in. There are no standard passwords: the first owner gets a link that works once. Without Razorpay keys, online payment is off and the store says so.

## 18. Before the first real order

The admin shows the same list under **Launch checklist**. The owner decides about the launch, not the software.

- [ ] Two-step sign-in set up for every staff account, and for GitHub, Railway, Razorpay, Resend, Cloudflare and the domain seller
- [ ] `DATA_KEY` and `BACKUP_KEY` copied into a password manager
- [ ] Domain connected through Cloudflare, and the back door locked
- [ ] Turnstile keys set
- [ ] Payments tested with Razorpay test keys, then one real order and its refund
- [ ] Lawyer has read the seven pages. They are approved in the admin
- [ ] Grievance officer named, and one person named for CERT-In
- [ ] GSTIN added, GST rates confirmed by an accountant
- [ ] Origin, manufacturer and importer on every product
- [ ] Repository made private: GitHub, **Settings**, **General**, **Danger Zone**. Branch `main` protected, so that the checks must pass
- [ ] Separate Shiprocket API user, and a Resend key that can only send
- [ ] One backup restored as practice, as in [operations.md](operations.md)
- [ ] Independent security test booked

## Report a problem

Write to the address on the contact page. Please do not open a public GitHub issue for a security problem.
