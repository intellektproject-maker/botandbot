# Incident plan

For the day when something is wrong: a break-in, stolen data, a fake site, a ransom note. Print it, because on that day the computer may be the problem.

**Fill in now**

| Role | Name | Phone |
| --- | --- | --- |
| Decides (owner) | | |
| Contact person for CERT-In | | |
| Looks after the store's technology | | |
| Lawyer | | |

## The first hour

1. **Write down the time** and what you saw. Take screenshots. The clocks for reporting start when you notice, not when you understand.
2. **Close the way in.** Use the smallest step that works:

| What happened | Step |
| --- | --- |
| A staff account is misused | Admin, **Staff and roles**, turn off "Can sign in" |
| Someone may have many sessions | Admin, **Security**, **Sign everyone out** |
| A key has leaked | Make a new key at the provider, put it in Railway, deploy, then delete the old one |
| The database password or `DATA_KEY` has leaked | New password in Railway. New `DATA_KEY`: see [Change a key](#change-a-key) |
| Wrong payments | Razorpay dashboard, block the key. Remove `RAZORPAY_KEY_ID` in Railway. Online payment is then off, and the store stays open |
| The whole store is in doubt | Railway, `store-web`, remove the deployment. Leave `store-db` alone |

3. **Keep the traces.** Do not delete anything, and do not restore a backup yet. Export the **Security** list and the **Audit log**. Daily logs: `python -m app.logs_archive 2027-01-31` in `store-api`. In Railway, download the logs of the day.
4. **Call your lawyer.** They help with the two reports below.

## Reports that the law asks for

| To | When | For what | How |
| --- | --- | --- | --- |
| **CERT-In** | Within **6 hours** of noticing | Break-in, changed pages, malicious code, stolen or leaked data, attacks on payments or servers, denial of service, fake sites and apps | incident@cert-in.org.in, phone 1800-11-4949, fax 1800-11-6969 |
| **The people concerned** | Without delay | Their personal data was lost, seen or changed | Email, and a note in the store |
| **Data Protection Board of India** | At once in short, in detail within **72 hours** | The same | The Board's website |
| Razorpay | At once | Anything about payments or its keys | Support in the dashboard |
| Police, cybercrime.gov.in or 1930 | At once | Money was taken | |

Sources: [CERT-In directions of 28 April 2022](https://en.vikaspedia.in/viewcontent/education/digital-litercy/information-security/directions-of-certin-on-information-security?lgn=en), [DPDP Rules 2025](https://www.auditdpdp.com/blog/dpdp-rules-2025-timeline/). The breach duties of the DPDP Rules apply from 13 May 2027, and CERT-In's apply now. Follow both from the start. A report with open questions in time is better than a complete one too late.

### Text for CERT-In

> Organisation: Intellekt Genie Pvt Ltd, Coimbatore. Contact: [name, phone, email].
> We noticed on [date, time, IST] that [what happened]. Affected: online store botandbot.in, hosted on Railway (Singapore).
> Kind of incident: [unauthorised access / data leak / …]. Known so far: [facts, IP addresses, times].
> Done so far: [steps]. We keep the logs and send more details as we learn them.

### Text for customers

> On [date] we found that [what happened]. It concerns [which data] of [who]. Card data is not concerned, because we never have it.
> We have [what you did]. Please [change your password / be careful with calls that ask for codes].
> Questions: [name, phone, email]. We are sorry.

## Repair

1. Find the way in, with the **Security** list, the **Audit log** and the daily logs. Close it, and test that it is closed.
2. Change every key that the intruder could have seen: `SECRET_KEY`, `DATA_KEY`, `BACKUP_KEY`, database, Razorpay, Shiprocket, Resend, Cloudflare.
3. If data was changed, restore the last good backup: [operations.md](operations.md). Compare the orders since then with Razorpay's list.
4. Open again. Watch the **Security** page every day for two weeks.
5. Within two weeks, write one page: what happened, why, what changes. Keep it for the Board.

## Change a key

| Key | Steps |
| --- | --- |
| `SECRET_KEY` | New value in `store-api`, deploy. Everyone signs in again, and links in old emails stop working |
| `DATA_KEY` | Set `new,old` with a comma and deploy. Run `python -m app.security.vault` in `store-api`. Then set only `new` and deploy. Keep the old one for as long as you keep old logs and backups |
| `BACKUP_KEY` | New value in `store-backup`. Older backups need the old key, so keep it for 30 days |

A new random value in Railway: type `${{secret(48)}}` as the value.

## Practise

Twice a year, 30 minutes: read this page together, call the numbers in the first table, and find out who signed in yesterday. Restore one backup.
