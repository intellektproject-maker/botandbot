# Testing

Every push to `main` runs four jobs on GitHub: **backend**, **frontend**, **images** and **browser**. Release only when all four are green.

| Check | Command | Covers |
| --- | --- | --- |
| API rules | `cd backend && uv run pytest -q` | 127 test functions: money, stock, payments, returns, rights, uploads, the assistant. Needs a PostgreSQL database named in `TEST_DATABASE_URL` |
| Code style | `uv run ruff check .`, `npm run lint`, `npm run typecheck` | |
| Interface parts | `cd frontend && npm test` | Vitest |
| Browser | `scripts/test-stack.sh`, then `npm run build && npm start`, then `npm run e2e -- --trace off` | Ten purchases on desktop and phone, and every page at 360, 768, 1024 and 1440 pixels for overflow, errors and accessibility (axe) |
| Containers and backup | The **images** job | The whole store starts, a backup goes to a bucket and comes back |
| Known package problems | `npm audit`, `uv run pip-audit` | |

`tests/doubles/server.py` stands in for Razorpay and Shiprocket. It signs, charges and refunds like the real ones, and can fail on purpose. The API refuses to use it in production.

## What is proven, and what is not

Proven on 29 December 2026, with stand-ins: the list above. Lighthouse gave 99 to 100 on a computer and 94 to 100 on a phone for the main pages.

**Not proven, because no account was connected yet:** real Razorpay payments and refunds, real Shiprocket bookings, Resend and SMTP delivery, Gemini and Groq answers, WhatsApp and Google sign-in. Part 3 of the [launch checklist](launch-checklist.md) covers these.
