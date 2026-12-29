"""Writes the two documents that must always match the code: docs/api.md and database/schema.md.
Run from backend/: .venv/bin/python ../scripts/docs.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

GROUPS = {"catalog": "Catalogue", "commerce": "Cart, orders, payments and delivery", "inventory": "Stock and purchasing", "users": "People and security", "content": "Content, projects, AI and support"}
KIND = {"INTEGER": "int", "BIGINT": "int", "BOOLEAN": "bool", "TEXT": "text", "JSONB": "json", "DATE": "date"}


def kind(c) -> str:
    t = str(c.type)
    return KIND.get(t) or ("timestamp" if t.startswith(("TIMESTAMP", "DATETIME")) else "decimal" if t.startswith("NUMERIC") else "text")


def schema() -> str:
    out = ["# Database schema", "", "Made from the SQLAlchemy models by `scripts/docs.py`. Do not edit by hand. The Alembic files in `backend/alembic/versions` build it.", "",
           "Money is `NUMERIC`, never a float. Times are stored with a time zone. `PK` is the primary key, `FK` points to another table, `UK` must be unique.", ""]
    tables: dict[str, list] = {}
    for m in User.registry.mappers:
        tables.setdefault(m.class_.__module__.rsplit(".", 1)[-1], []).append(m.local_table)
    out += ["## How the main tables connect", "", "```mermaid", "erDiagram"]
    main = {"users", "addresses", "carts", "cart_items", "orders", "order_items", "payments", "payment_events", "refunds", "shipments", "invoices", "products", "product_variants", "categories", "kit_items", "inventory_levels", "warehouses", "stock_reservations", "returns", "project_templates", "project_template_items", "reviews", "coupons", "quotations"}
    seen = set()
    everything = sorted({t for g in tables.values() for t in g}, key=lambda t: t.name)
    for t in everything:
        for c in sorted(t.columns, key=lambda c: c.name):
            for fk in c.foreign_keys:
                p = fk.column.table.name
                if t.name in main and p in main and (p, t.name) not in seen and p != t.name:
                    seen.add((p, t.name))
                    out.append(f"  {p} {'|o' if c.nullable else '||'}--o{{ {t.name} : \"{c.name}\"")
    out += ["```", ""]
    for g, title in GROUPS.items():
        out += [f"## {title}", ""]
        for t in sorted(tables[g], key=lambda t: t.name):
            out += [f"### {t.name}", "", "| Column | Type | Notes |", "|---|---|---|"]
            for c in t.columns:
                fk = next(iter(c.foreign_keys), None)
                notes = ["PK"] if c.primary_key else []
                notes += [f"FK to `{fk.column.table.name}`"] if fk else []
                notes += ["UK"] if c.unique else []
                notes += ["may be empty"] if c.nullable else []
                out.append(f"| {c.name} | {kind(c)} | {', '.join(notes)} |")
            out.append("")
    return "\n".join(out)


def api() -> str:
    s = app.openapi()
    out = ["# API", "", f"Made from the running code by `scripts/docs.py`: {sum(len(v) for v in s['paths'].values())} operations. Do not edit by hand.", "",
           "- **Address:** `/api/v1` on the store's own domain. The website passes these calls to the backend, so there is no second public address and no CORS to set up.",
           "- **Sign-in:** a session cookie that scripts cannot read (`HttpOnly`, `Secure`, `SameSite=Lax`). There are no API keys for customers or staff.",
           "- **Changes:** every POST, PUT, PATCH and DELETE needs the `X-CSRF-Token` header. Get its value from `GET /api/v1/auth/csrf`. Webhooks are the exception: they are checked by signature.",
           "- **Placing an order** also needs an `Idempotency-Key` header, so a double click cannot make two orders.",
           "- **Guests** read their own order with the `X-Order-Token` header. The token is shown once, when the order is placed.",
           '- **Errors** always look like `{"error": {"code": "...", "message": "...", "details": ...}}`. The message is written for the customer.',
           "- **Live reference:** in development, open `http://localhost:8000/docs`. It is off in production.", ""]
    groups: dict[str, list] = {}
    for path, ops in s["paths"].items():
        for method, op in ops.items():
            groups.setdefault(op.get("tags", ["other"])[0], []).append((path, method.upper(), op))
    for tag in sorted(groups, key=lambda t: (t == "admin", t)):
        out += [f"## {tag.capitalize()}", "", "| Method | Path | What it does |", "|---|---|---|"]
        for path, method, op in sorted(groups[tag], key=lambda r: r[:2]):
            note = (op.get("description") or op.get("summary") or "").split("\n")[0].replace("|", "/")
            out.append(f"| {method} | `{path}` | {note} |")
        out.append("")
    return "\n".join(out)


(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "database").mkdir(exist_ok=True)
(ROOT / "docs/api.md").write_text(api() + "\n")
(ROOT / "database/schema.md").write_text(schema() + "\n")
print("docs/api.md and database/schema.md are up to date.")
