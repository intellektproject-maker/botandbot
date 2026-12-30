# Botandbot

The online store for robotics and electronics parts at botandbot.in, run by Intellekt Genie Pvt Ltd, Coimbatore. It sells across India: catalogue and kits, GST invoices, Razorpay payments, couriers, returns, quotations for businesses, and an admin that needs no code.

**Preview:** https://store-web-production-34ec1069.up.railway.app (hidden from search engines until launch)

## Run it on your computer

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) on Windows, macOS or Linux.

```
git clone https://github.com/intellektproject-maker/botandbot
cd botandbot
docker compose up -d --build
docker compose run --rm api python -m app.seed --demo
docker compose run --rm api python -m app.seed create-admin you@example.com
```

Open http://localhost:3000. The last command prints a link for choosing the admin password. Emails that the store would send appear at http://localhost:8025, and nothing leaves your computer.

No keys are needed to look around. To try payments or couriers, copy `.env.example` to `.env` and add **test** keys.

## Where things are

| Folder | What is in it |
| --- | --- |
| `frontend/` | The shop and the admin: Next.js, React, TypeScript, Tailwind |
| `backend/` | The API and the background worker: FastAPI, SQLAlchemy, PostgreSQL |
| `database/` | The table list and diagram, made from the code |
| `docker/`, `infrastructure/` | The backup image, and the setup for one Linux server with HTTPS |
| `scripts/` | Backup and restore, API documents, the test store |
| `tests/doubles/` | Local stand-ins for Razorpay and Shiprocket |

## Documents

| Read this | When |
| --- | --- |
| [Admin guide](docs/admin-guide.md) | You run the store |
| [Launch checklist](docs/launch-checklist.md) | Before the first real order: accounts, keys, costs, tests |
| [Deployment](docs/deployment.md) | You put it online, connect the domain, or move host |
| [Operations](docs/operations.md) | Backups, restore, monitoring, and what to do when something fails |
| [Architecture](docs/architecture.md) | You change the code: modules, decisions, entity diagram |
| [Flows and sitemap](docs/flows.md) | You need the purchase, payment, delivery, return or admin flow |
| [API](docs/api.md) and [database](database/schema.md) | You need an address, a field or a table |
| [Security checklist](docs/security.md) and [test report](docs/security-tests.md) | You want to know what protects the store, and what is proven |
| [Cloudflare](docs/cloudflare.md) | You connect the domain: firewall, robots, certificate |
| [Incident plan](docs/incident-response.md) | Something is wrong: a break-in, leaked data, a fake site |
| [Privacy](docs/privacy.md) | Someone asks for their data, or you add a tool that sees customers |
| [Design](docs/design.md) | You add a page: colours, type, motion, sources and licences |
| [Testing](docs/testing.md) | You run the checks, or want to know what is proven |
| [Roadmap](docs/roadmap.md) | What is done, and what could come next |

## Rules for changes

- Never put a key, password or customer detail in this repository. It is public.
- Prices and totals come only from `backend/app/services/pricing.py`. Never trust a number sent by the browser.
- An order becomes paid only in `backend/app/services/payments.py`, after Razorpay itself confirms the payment.
- A change to a table needs an Alembic migration. After it, run `python ../scripts/docs.py` from `backend/`.
