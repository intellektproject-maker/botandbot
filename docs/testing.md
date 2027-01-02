# Testing

Every push to `main` runs five jobs on GitHub: **backend**, **frontend**, **security**, **images** and **browser**. Release only when all five are green.

| Check | Command | Covers |
| --- | --- | --- |
| API rules | `cd backend && uv run pytest -q` | 219 tests: money, stock, payments, returns, rights, attacks, privacy, encryption, a rush of visitors, uploads, the assistant. Needs a PostgreSQL database named in `TEST_DATABASE_URL` |
| Code style | `uv run ruff check .`, `npm run lint`, `npm run typecheck` | |
| Interface parts | `cd frontend && npm test` | Vitest |
| Browser | `scripts/test-stack.sh`, then `npm run build && npm start`, then `npm run e2e -- --trace off` | Purchases, sign-in, two-step and consent on desktop and phone, and every page at 360, 768, 1024 and 1440 pixels for overflow, errors and accessibility (axe) |
| Containers and backup | The **images** job | The whole store starts, an encrypted backup goes to a bucket and comes back, a wrong key opens nothing. Trivy finds no serious known problem in our containers |
| Secrets and risky code | The **security** job | gitleaks over every version of every file, and bandit |
| Attacks | `scripts/attack-test.sh` | OWASP ZAP and Schemathesis against a local copy, about 20 minutes. Results: [security-tests.md](security-tests.md) |
| Known package problems | `npm audit`, `uv run pip-audit` | |

`tests/doubles/server.py` stands in for Razorpay and Shiprocket. It signs, charges and refunds like the real ones, and can fail on purpose. The API refuses to use it in production.

## What is proven, and what is not

Proven on 30 December 2026, with stand-ins: the list above. Lighthouse gave 99 to 100 on a computer and 94 to 100 on a phone for the main pages.

**Not proven, because no account was connected yet:** real Razorpay payments and refunds, real Shiprocket bookings, SMTP delivery, Gemini and Groq answers, WhatsApp and Google sign-in. Part 3 of the [launch checklist](launch-checklist.md) covers these. Resend is proven: on 2 January 2027 the live store sent a password email, and Resend showed it as delivered.
