import io
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from conftest import TN, Shopper, count, get_order, levels, warehouse
from sqlalchemy import select

from app.models import AuditLog, Category, Notification, Product, ProductVariant, TaxClass
from app.security.core import ROLES

GETS = {"/admin/dashboard": "reports.view", "/admin/products": "products.manage", "/admin/inventory": "inventory.manage", "/admin/purchase-orders": "inventory.manage", "/admin/orders": "orders.view", "/admin/payments": "payments.view", "/admin/refunds": "payments.view", "/admin/payment-events": "payments.view",
        "/admin/invoices": "invoices.manage", "/admin/credit-notes": "invoices.manage", "/admin/shipments": "shipments.manage", "/admin/returns": "orders.manage", "/admin/customers": "customers.view", "/admin/staff": "staff.manage", "/admin/reviews": "reviews.moderate", "/admin/questions": "reviews.moderate",
        "/admin/tickets": "support.manage", "/admin/quotations": "quotes.manage", "/admin/campaigns": "marketing.manage", "/admin/settings": "settings.manage", "/admin/audit-logs": "audit.view", "/admin/notifications": "support.manage", "/admin/ai/insights": "ai.use", "/admin/ai/drafts": "ai.use", "/admin/r/coupons": "marketing.manage",
        "/admin/r/categories": "products.manage", "/admin/r/pages": "content.manage", "/admin/r/tax-classes": "settings.manage", "/admin/r/suppliers": "inventory.manage"}
EXTRA = {"/admin/products": {"products.manage", "inventory.manage", "quotes.manage"}}


def test_every_admin_page_checks_its_permission(staff, customer, shopper):
    c = customer()
    people = {r: staff(r) for r in ROLES}
    for path, code in GETS.items():
        shopper.api("GET", path, 401)
        c.api("GET", path, 403)
        for role, codes in ROLES.items():
            allowed = bool(EXTRA.get(path, {code}) & set(codes))
            people[role].api("GET", path, 200 if allowed else 403)


def test_every_admin_route_refuses_customers_and_guests(customer, shopper):
    """Walks the real route table, so a new admin route without a check fails here."""
    from app.main import app
    c, n = customer(), 0
    for path, ops in app.openapi()["paths"].items():
        if "/admin" not in path:
            continue
        for method in ops:
            url = path.replace("/api/v1", "", 1)
            for name in ("{number}", "{name}", "{row_id}", "{group}", "{kind}", "{action}"):
                url = url.replace(name, {"{name}": "coupons", "{group}": "seller", "{kind}": "image", "{action}": "send", "{number}": "BB1"}.get(name, "1"))
            import re
            url = re.sub(r"\{\w+\}", "1", url)
            for who, code in ((shopper, 401), (c, 403)):
                r = who.request(method.upper(), f"/api/v1{url}", headers={"Idempotency-Key": "abcdefgh"})
                assert r.status_code in (code, 422), f"{method} {url} {r.status_code}"
                if r.status_code == 422:  # rejected on shape before auth ran: make sure that really is the reason
                    assert r.json()["error"]["code"] == "validation"
            n += 1
    assert n > 70


def test_cost_price_needs_its_own_permission(staff, product):
    v = product(cost_price=42)
    boss, cat = staff(), staff("Catalogue manager")
    assert boss.api("GET", f"/admin/products/{v.product_id}")["variants"][0]["cost_price"] == "42.00"
    assert cat.api("GET", f"/admin/products/{v.product_id}")["variants"][0]["cost_price"] is None
    r = staff("Operations").api("GET", "/admin/reports/inventory", params={"format": "csv"})
    assert "cost" not in r.text.lower()


def body(db, **kw) -> dict:
    n = next(count)
    return {"name": f"Admin made {n}", "status": "active", "category_id": db.scalar(select(Category.id).where(Category.slug == "gps")), "tax_class_id": db.scalar(select(TaxClass.id).where(TaxClass.rate == 18)), "description": "<p onclick='x()'>Hello</p><script>alert(1)</script>",
            "variants": [{"sku": f"ADM-{n}", "price": "200", "sale_price": "150", "tiers": [{"min_qty": 5, "unit_price": "140"}]}], "specs": {"interface": "UART"}, "tags": ["new thing"], **kw}


def test_product_create_edit_and_clean_html(staff, shopper, db):
    s = staff("Catalogue manager")
    b = body(db)
    made = s.api("POST", "/admin/products", 201, json=b)
    p = shopper.api("GET", f"/products/{made['slug']}")
    assert "script" not in p["description"] and "onclick" not in p["description"] and p["price"] == "150.00" and p["specs"][0]["value"] == "UART"
    full = s.api("GET", f"/admin/products/{made['id']}")
    full["variants"][0]["price"] = "180"
    full["variants"].append({"sku": b["variants"][0]["sku"] + "-B", "price": "220", "title": "Large"})
    s.api("PUT", f"/admin/products/{made['id']}", json=full)
    assert len(shopper.api("GET", f"/products/{made['slug']}")["variants"]) == 2
    assert s.request("POST", "/api/v1/admin/products", json={**body(db), "variants": b["variants"]}).status_code == 409
    s.api("POST", "/admin/products", 422, json=body(db, variants=[{"sku": "Z", "price": "10", "sale_price": "20"}]))
    assert db.scalar(select(AuditLog.id).where(AuditLog.action == "product.update", AuditLog.entity_id == str(made["id"])))


def test_product_cannot_take_another_products_variant(staff, db, product):
    other = product()
    s = staff()
    s.api("POST", "/admin/products", 422, json=body(db, variants=[{"id": other.id, "sku": "STEAL", "price": "1"}]))


def test_bulk_import_previews_then_applies(staff, db, product):
    a = product(price=100, stock=10)
    s = staff()
    csv = f"sku,price,stock,name,category,gst_rate\n{a.sku},120,25,,,\nIMP-{a.id},99,5,Imported part,gps,18\n"
    r = s.api("POST", "/admin/products/import", files={"file": ("x.csv", csv.encode(), "text/csv")})
    assert r["applied"] is False and r["created"] == 1 and levels(db, a)[0] == 10
    s.api("POST", "/admin/products/import?apply=true", files={"file": ("x.csv", csv.encode(), "text/csv")})
    db.expire_all()
    assert db.get(ProductVariant, a.id).price == 120 and levels(db, a)[0] == 25
    new = db.scalar(select(ProductVariant).where(ProductVariant.sku == f"IMP-{a.id}"))
    assert new.product.status == "draft" and levels(db, new)[0] == 5
    bad = f"sku,price\n{a.sku},130\nNOPE-1,1\n"
    s.api("POST", "/admin/products/import?apply=true", 422, files={"file": ("x.csv", bad.encode(), "text/csv")})
    db.expire_all()
    assert db.get(ProductVariant, a.id).price == 120  # all or nothing
    twice = f"sku,price\n{a.sku},130\n{a.sku.lower()},140\n"
    assert "twice" in s.api("POST", "/admin/products/import", files={"file": ("x.csv", twice.encode(), "text/csv")})["errors"][0]["message"]


def test_excel_import(staff, db, product):
    from openpyxl import Workbook
    a = product(price=100)
    wb = Workbook()
    wb.active.append(["SKU", "Sale Price"])
    wb.active.append([a.sku, 80])
    buf = io.BytesIO()
    wb.save(buf)
    staff().api("POST", "/admin/products/import?apply=true", files={"file": ("x.xlsx", buf.getvalue())})
    db.expire_all()
    assert db.get(ProductVariant, a.id).sale_price == 80


def test_exports_cannot_carry_spreadsheet_formulas(staff, product, db):
    v = product(category="gps")
    db.get(Product, v.product_id).name = '=HYPERLINK("http://evil","x")'
    db.commit()
    text = staff().api("GET", "/admin/reports/inventory", params={"format": "csv"}).text
    assert "'=HYPERLINK" in text or '"\'=HYPERLINK' in text


def test_stock_adjust_transfer_and_history(staff, db, product):
    from app.models import Warehouse
    v = product(stock=10)
    s = staff("Operations")
    main, other = warehouse(db).id, db.scalar(select(Warehouse.id).where(Warehouse.code == "CHN"))
    s.api("POST", "/admin/inventory/transfer", json={"variant_id": v.id, "from_warehouse_id": main, "to_warehouse_id": other, "qty": 4})
    s.api("POST", "/admin/inventory/transfer", 409, json={"variant_id": v.id, "from_warehouse_id": main, "to_warehouse_id": other, "qty": 40})
    s.api("POST", "/admin/inventory/adjust", json={"variant_id": v.id, "warehouse_id": main, "delta": -2, "note": "Counted again"})
    s.api("POST", "/admin/inventory/adjust", 409, json={"variant_id": v.id, "warehouse_id": main, "delta": -200, "note": "Too many"})
    assert levels(db, v) == (8, 0)
    assert len(s.api("GET", "/admin/inventory/movements", params={"variant_id": v.id})["items"]) >= 4


def test_purchase_order_receiving(staff, db, product):
    from app.models import Supplier
    v = product(stock=0)
    s = staff("Operations")
    sup = db.scalar(select(Supplier.id))
    po = s.api("POST", "/admin/purchase-orders", 201, json={"supplier_id": sup, "warehouse_id": warehouse(db).id, "items": [{"variant_id": v.id, "qty": 10, "unit_cost": "60"}]})
    s.api("POST", f"/admin/purchase-orders/{po['id']}/send")
    line = str(po["items"][0]["id"])
    assert s.api("POST", f"/admin/purchase-orders/{po['id']}/receive", json={"items": {line: 6}})["status"] == "partial"
    s.api("POST", f"/admin/purchase-orders/{po['id']}/receive", 422, json={"items": {line: 6}})
    assert s.api("POST", f"/admin/purchase-orders/{po['id']}/receive", json={"items": {line: 4}})["status"] == "received"
    assert levels(db, v)[0] == 10


def test_crud_registry_guards(staff, db):
    s = staff()
    s.api("GET", "/admin/r/users", 404)
    code = f"NEW{next(count)}"
    row = s.api("POST", "/admin/r/coupons", 201, json={"code": code.lower(), "kind": "percent", "value": "10", "used_count": 999, "is_active": True})
    assert row["code"] == code and row["used_count"] == 0
    s.api("POST", "/admin/r/coupons", 409, json={"code": code, "kind": "percent", "value": "10"})
    s.api("POST", "/admin/r/coupons", 409, json={"code": code + "X", "kind": "percent", "value": "500"})
    s.api("POST", "/admin/r/coupons", 422, json={"code": code + "Y", "kind": "bogus", "value": "5"})
    top = db.scalar(select(Category).where(Category.slug == "sensors"))
    kid = db.scalar(select(Category).where(Category.parent_id == top.id))
    s.api("PUT", f"/admin/r/categories/{top.id}", 422, json={"parent_id": kid.id})
    s.api("DELETE", f"/admin/r/categories/{top.id}", 409)
    page = s.api("GET", "/admin/r/pages")["items"][0]
    out = s.api("PUT", f"/admin/r/pages/{page['id']}", json={"body": "<h2>Hi</h2><img src=x onerror=alert(1)><iframe src='//evil'></iframe>"})
    assert "onerror" not in out["body"] and "iframe" not in out["body"]


def test_staff_cannot_raise_their_own_powers(staff, db):
    from app.models import Role
    boss = staff()
    owner = db.scalar(select(Role.id).where(Role.name == "Owner"))
    boss.api("PUT", f"/admin/staff/{boss.user_id}", 409, json={"role_ids": [owner]})
    boss.api("POST", "/admin/roles", 201, json={"name": f"People {next(count)}", "permissions": ["staff.manage"]})
    role = db.scalar(select(Role).order_by(Role.id.desc()))
    helper = staff(role.name)
    helper.api("POST", "/admin/roles", 403, json={"name": "Sneaky", "permissions": ["payments.refund"]})
    helper.api("PUT", f"/admin/roles/{role.id}", 403, json={"name": role.name, "permissions": ["staff.manage", "payments.refund"]})
    helper.api("POST", "/admin/staff", 403, json={"name": "Friend", "email": f"f{next(count)}@example.com", "role_ids": [owner]})
    helper.api("PUT", f"/admin/staff/{boss.user_id}", 403, json={"role_ids": [role.id], "is_active": False})
    victim = staff("Marketing")
    boss.api("PUT", f"/admin/staff/{victim.user_id}", json={"role_ids": [], "is_active": False})
    victim.api("GET", "/admin/campaigns", 401)


def test_quotation_to_order(shopper, staff, product, db):
    v = product(price=100, stock=100)
    mail = f"school{next(count)}@example.com"
    q = shopper.api("POST", "/quotations", 201, json={"kind": "bulk", "name": "Lab Teacher", "organisation": "Test School", "organisation_type": "School", "email": mail, "phone": "9876543210", "requirement": "Forty boards for a new lab", "items": [{"variant_id": v.id, "qty": 40}]})
    s = staff("Support")
    row = next(x for x in s.api("GET", "/admin/quotations")["items"] if x["number"] == q["number"])
    from datetime import date, timedelta
    priced = {"items": [{"variant_id": v.id, "qty": 40, "unit_price": "70"}], "shipping_charge": "200", "valid_until": str(date.today() + timedelta(days=10)), "send": True}
    s.api("PUT", f"/admin/quotations/{row['id']}", json=priced)
    n = db.scalar(select(Notification).where(Notification.recipient == mail, Notification.template == "quote_ready"))
    token = n.link.split("token=")[1]
    h = {"X-Quote-Token": token}
    Shopper().api("GET", f"/quotations/{q['number']}", 404)
    seen = shopper.request("GET", f"/api/v1/quotations/{q['number']}", headers=h, params={"token": token})
    assert seen.status_code == 200, seen.text
    up = f"/api/v1/quotations/{q['number']}/purchase-order"
    pdf = shopper.get(f"/api/v1/quotations/{q['number']}/pdf", params={"token": token}).content
    assert pdf.startswith(b"%PDF")
    assert shopper.request("POST", up, files={"file": ("po.pdf", b"<html>not a pdf</html>")}, params={"token": token}).status_code == 415
    assert Shopper().request("POST", up, files={"file": ("po.pdf", pdf)}, params={"token": "guess"}).status_code == 404
    assert shopper.request("POST", up, files={"file": ("po.pdf", pdf)}, params={"token": token}).status_code == 200
    assert s.get(f"/api/v1/admin/quotations/{row['id']}/po").content == pdf
    r = shopper.request("POST", f"/api/v1/quotations/{q['number']}/accept", headers=h, params={"token": token}, json={"shipping_address": TN, "payment_method": "offline", "accept_terms": True})
    assert r.status_code == 200, r.text
    order = get_order(db, r.json())
    assert order.grand_total == Decimal(3000) and levels(db, v)[1] == 40
    boss = staff("Finance")
    boss.api("POST", f"/admin/orders/{order.number}/offline-payment", 422, json={"amount": "1", "method": "Bank transfer", "reference": "UTR1"})
    boss.api("POST", f"/admin/orders/{order.number}/offline-payment", json={"amount": "3000", "method": "Bank transfer", "reference": "UTR1"})
    assert get_order(db, r.json()).status == "confirmed" and levels(db, v) == (60, 0)


def test_campaign_reaches_only_people_who_agreed(staff, customer, shopper, db):
    yes = f"news{next(count)}@example.com"
    waiting = f"waiting{next(count)}@example.com"
    for email in (yes, waiting):
        shopper.api("POST", "/newsletter", 201, json={"email": email})
    link = next(n.link for n in db.scalars(select(Notification).where(Notification.recipient == yes)))
    shopper.api("POST", "/newsletter/confirm", 400, json={"email": waiting, "sig": parse_qs(urlparse(link).query)["sig"][0]})
    shopper.api("POST", "/newsletter/confirm", json={"email": yes, "sig": parse_qs(urlparse(link).query)["sig"][0]})
    no = customer().email
    s = staff("Marketing")
    c = s.api("POST", "/admin/campaigns", 201, json={"name": "Test", "subject": "Hello makers", "body": "New sensors are here this week."})
    s.api("POST", f"/admin/campaigns/{c['id']}/send")
    s.api("POST", f"/admin/campaigns/{c['id']}/send", 409)
    got = set(db.scalars(select(Notification.recipient).where(Notification.dedupe_key.like(f"email:campaign:{c['id']}:%"))))
    assert yes in got and no not in got and waiting not in got  # signing up is not enough: the address has to say yes itself


def test_tickets(customer, staff, db):
    c = customer()
    t = c.api("POST", "/support/tickets", 201, json={"name": "Test Person", "email": c.email, "subject": "Board not detected", "message": "My board does not show up."})
    s = staff("Support")
    row = next(x for x in s.api("GET", "/admin/tickets")["items"] if x["number"] == t["number"])
    s.api("POST", f"/admin/tickets/{row['id']}", json={"body": "Secret staff note", "internal": True})
    s.api("POST", f"/admin/tickets/{row['id']}", json={"body": "Please try another cable"})
    mine = c.get("/api/v1/support/tickets").text
    assert "another cable" in mine and "Secret staff note" not in mine
    customer().api("POST", f"/support/tickets/{row['id']}/reply", 404, json={"message": "Not my ticket"})


def test_settings_validation(staff):
    s = staff()
    s.api("PUT", "/admin/settings/seller", 422, json={"gstin": "33AAAAA0000A1Z5"})
    s.api("PUT", "/admin/settings/branding", 422, json={"color_primary": "red;}"})
    s.api("PUT", "/admin/settings/checkout", 422, json={"secret_backdoor": True})
    s.api("PUT", "/admin/settings/branding", json={"tagline": "Build. Innovate. Create."})


def test_dashboard_numbers_match_orders(staff, shopper, product):
    s = staff()
    before = s.api("GET", "/admin/dashboard")
    shopper.buy(product(price=1500))
    after = s.api("GET", "/admin/dashboard")
    assert Decimal(str(after["sales"])) - Decimal(str(before["sales"])) == 1500 and after["orders"] == before["orders"] + 1
    for r in s.api("GET", "/admin/reports"):
        for f in ("json", "csv", "xlsx"):
            s.api("GET", f"/admin/reports/{r['name']}", params={"format": f})


def test_parallel_stock_adjustments_do_not_lose_updates(staff, db, product):
    v = product(stock=0)
    s, wid = staff(), warehouse(db).id
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: s.api("POST", "/admin/inventory/adjust", json={"variant_id": v.id, "warehouse_id": wid, "delta": 5, "note": "Parallel"}), range(8)))
    assert levels(db, v)[0] == 40
