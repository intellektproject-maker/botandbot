from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from conftest import KA, TN, Shopper, count, get_order, levels
from sqlalchemy import select, text, update

from app.models import Coupon, Invoice, Promotion, StockReservation, utcnow
from app.services import store_settings
from app.workers.jobs import expire_orders


def D(x) -> Decimal:
    return Decimal(str(x))


def test_guest_cart_persists_merges_and_keeps_saved_items(customer, product, new_shopper):
    a, b = product(), product()
    c = customer()
    c.add(a, 1)
    c.api("POST", "/auth/logout")
    c.add(a, 2)
    c.add(b, 1)
    item = next(i for i in c.api("GET", "/cart")["items"] if i["variant_id"] == b.id)
    c.api("PATCH", f"/cart/items/{item['id']}", json={"saved_for_later": True})
    c.api("POST", "/auth/login", json={"email": c.email, "password": "correct horse battery"})
    cart = c.api("GET", "/cart")
    assert [(i["variant_id"], i["qty"]) for i in cart["items"]] == [(a.id, 3)] and cart["saved"][0]["variant_id"] == b.id


def test_cart_items_belong_to_one_cart(product, new_shopper):
    a, b = new_shopper(), new_shopper()
    item = a.add(product())["items"][0]
    b.api("PATCH", f"/cart/items/{item['id']}", 404, json={"qty": 5})
    b.api("DELETE", f"/cart/items/{item['id']}", 404)


def test_browser_prices_are_ignored(shopper, product):
    v = product(price=250)
    r = shopper.api("POST", "/cart/items", json={"variant_id": v.id, "qty": 1, "price": 1, "unit_price": 1})
    assert D(r["totals"]["items_total"]) == 250


def test_quantity_limits_and_stock(shopper, product):
    v = product(stock=5, min_qty=2, max_qty=4)
    shopper.add(v, 1, expect=422)
    shopper.add(v, 5, expect=422)
    shopper.add(product(stock=3), 4, expect=409)
    shopper.add(product(stock=0), 1, expect=409)


@pytest.mark.parametrize("address,igst", [(TN, False), (KA, True)])
def test_gst_split(shopper, product, db, address, igst):
    v = product(price=118)
    o = shopper.buy(v, 2, address=address)
    order = get_order(db, o)
    line = order.items[0]
    assert (line.taxable_value, line.tax_amount, line.line_total) == (D("200.00"), D("36.00"), D("236.00"))
    inv = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
    assert inv.taxable_value + inv.cgst + inv.sgst + inv.igst == inv.total == order.grand_total
    assert (inv.igst > 0) == igst and (inv.cgst == inv.sgst) and (inv.cgst > 0) != igst


def test_mixed_rates_and_discount_add_up_to_the_paisa(shopper, product, db):
    a, b, c = product(price=99.99, gst=18), product(price=33.33, gst=5), product(price=7.77, gst=0)
    db.add(Coupon(code=f"C{next(count)}X", kind="percent", value=13))
    db.commit()
    code = db.scalar(select(Coupon.code).order_by(Coupon.id.desc()))
    for v, q in ((a, 3), (b, 2), (c, 7)):
        shopper.add(v, q)
    shopper.api("PUT", "/cart/coupon", json={"code": code.lower()})
    o = shopper.checkout()
    order = get_order(db, o)
    assert sum(i.line_total for i in order.items) == order.items_total - order.coupon_discount
    assert order.grand_total == order.items_total - order.coupon_discount + order.shipping_total
    assert all(i.taxable_value + i.tax_amount == i.line_total for i in order.items)


def test_coupon_rules(customer, product, db):
    n = next(count)
    v = product(price=500, stock=50)
    db.add_all([Coupon(code=f"MIN{n}", kind="fixed", value=50, min_order=1000), Coupon(code=f"OLD{n}", kind="fixed", value=50, ends_at=utcnow() - timedelta(days=1)), Coupon(code=f"ONE{n}", kind="percent", value=50, max_discount=100, usage_limit=1), Coupon(code=f"FIRST{n}", kind="fixed", value=50, first_order_only=True)])
    db.commit()
    c = customer()
    c.add(v)
    for bad in (f"MIN{n}", f"OLD{n}", "NOPE"):
        assert c.request("PUT", "/api/v1/cart/coupon", json={"code": bad}).status_code in (404, 409, 422)
    cart = c.api("PUT", "/cart/coupon", json={"code": f"ONE{n}"})
    assert D(cart["totals"]["coupon_discount"]) == 100
    c.checkout()
    d = customer()
    d.add(v)
    assert d.request("PUT", "/api/v1/cart/coupon", json={"code": f"ONE{n}"}).status_code in (409, 422)  # used up
    d.api("PUT", "/cart/coupon", json={"code": f"FIRST{n}"})
    d.checkout(method="cod")
    d.add(v)
    assert d.request("PUT", "/api/v1/cart/coupon", json={"code": f"FIRST{n}"}).status_code in (409, 422)


def test_single_use_coupon_under_concurrency(product, db):
    code = f"RACE{next(count)}"
    v = product(price=500, stock=50)
    db.add(Coupon(code=code, kind="fixed", value=100, usage_limit=1))
    db.commit()
    people = [Shopper() for _ in range(5)]
    for i, p in enumerate(people):
        p.email = f"race{i}-{code}@example.com"
        p.add(v)
        p.api("PUT", "/cart/coupon", json={"code": code})
    with ThreadPoolExecutor(5) as pool:
        codes = list(pool.map(lambda p: p.request("POST", "/api/v1/checkout", headers={"Idempotency-Key": f"race-{p.email}"[:80]}, json={"email": p.email, "shipping_address": TN, "payment_method": "cod", "accept_terms": True}).status_code, people))
    assert codes.count(201) == 1, codes
    db.expire_all()
    assert db.scalar(select(Coupon.used_count).where(Coupon.code == code)) == 1


def test_tier_and_promotion_prices(shopper, product, db):
    from app.models import PriceTier
    v = product(price=100, stock=100)
    db.add(PriceTier(variant_id=v.id, min_qty=10, unit_price=80))
    db.commit()
    assert D(shopper.add(v, 9)["totals"]["items_total"]) == 900
    assert D(shopper.add(v, 1)["totals"]["items_total"]) == 800
    w = product(price=200)
    db.add(Promotion(name="t", kind="percent", value=25, product_id=w.product_id, starts_at=utcnow() - timedelta(hours=1), ends_at=utcnow() + timedelta(hours=1)))
    db.commit()
    assert D(Shopper().add(w)["totals"]["items_total"]) == 150


def test_changed_total_stops_the_order(shopper, product):
    shopper.add(product(price=100))
    r = shopper.checkout(expect=409, expected_total="1.00")
    assert r["error"]["code"] == "total_changed"


def test_pin_must_match_state(shopper, product):
    shopper.add(product())
    assert shopper.checkout(expect=422, address={**TN, "state_code": "29"})["error"]["code"] == "pin_state_mismatch"
    shopper.checkout(expect=422, address={**TN, "phone": "12345"})
    shopper.checkout(expect=422, address={**TN, "pincode": "012345"})


def test_business_invoice_needs_a_valid_matching_gstin(shopper, product, db):
    shopper.add(product(), 1)
    shopper.checkout(expect=422, gstin="33AAAAA0000A1Z5")  # wrong check digit
    shopper.checkout(expect=422, gstin="27AAPFU0939F1ZV", company_name="Test LLP")  # Maharashtra GSTIN, Tamil Nadu address
    mh = {**TN, "state_code": "27", "pincode": "400001", "city": "Mumbai"}
    o = shopper.checkout(gstin="27AAPFU0939F1ZV", company_name="Test LLP", address=mh, method="cod")
    inv = db.scalar(select(Invoice).where(Invoice.order_id == get_order(db, o).id))
    assert inv.snapshot["customer"]["gstin"] == "27AAPFU0939F1ZV"


def test_double_click_makes_one_order(shopper, product, db):
    v = product(stock=5)
    shopper.add(v)
    a = shopper.checkout(key="same-key-123")
    b = shopper.checkout(key="same-key-123")
    assert a["order_number"] == b["order_number"] and levels(db, v) == (5, 1)


def test_last_item_sells_once(product, db):
    v = product(stock=3)
    people = [Shopper() for _ in range(10)]
    for i, p in enumerate(people):
        p.email = f"last{i}@example.com"
        p.add(v)
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda x: x[1].request("POST", "/api/v1/checkout", headers={"Idempotency-Key": f"last-item-{x[0]}"}, json={"email": x[1].email, "shipping_address": TN, "payment_method": "razorpay", "accept_terms": True}).status_code, enumerate(people)))
    assert codes.count(201) == 3 and codes.count(409) == 7, codes
    assert levels(db, v) == (3, 3)


def test_database_refuses_oversell_and_history_edits(product, db, shopper, staff):
    from sqlalchemy.exc import DBAPIError
    v = product(stock=1)
    shopper.buy(product())  # both logs need a row, because the rule runs per row
    staff().api("PUT", "/admin/settings/branding", json={"tagline": "Build. Innovate. Create."})
    with pytest.raises(DBAPIError):
        db.execute(text("UPDATE inventory_levels SET reserved = 5 WHERE variant_id = :v"), {"v": v.id})
    db.rollback()
    for table in ("order_status_history", "audit_logs"):
        with pytest.raises(DBAPIError, match="append only"):
            db.execute(text(f"UPDATE {table} SET note = 'changed'"))  # noqa: S608 - fixed names
        db.rollback()


def test_expired_hold_is_released(shopper, product, db):
    v = product(stock=2)
    shopper.add(v, 2)
    o = shopper.checkout()
    assert levels(db, v) == (2, 2)
    assert expire_orders() == 0
    db.execute(update(StockReservation).where(StockReservation.order_id == get_order(db, o).id).values(expires_at=utcnow() - timedelta(minutes=1)))
    db.commit()
    assert expire_orders() >= 1
    assert levels(db, v) == (2, 0) and get_order(db, o).status == "cancelled"
    assert shopper.api("GET", "/cart")["count"] == 2  # the cart survives an unpaid order


def test_cod_flow_and_limits(shopper, product, db):
    v = product(price=6000)
    shopper.add(v)
    shopper.checkout(expect=422, method="cod")  # above the limit
    s = Shopper()
    w = product(price=300)
    s.add(w)
    o = s.checkout(method="cod")
    order = get_order(db, o)
    assert (order.status, order.payment_status, order.cod_fee) == ("confirmed", "pending", D("40.00"))
    assert levels(db, w) == (9, 0) and s.api("GET", "/cart")["count"] == 0


def test_battery_restriction(shopper, product):
    v = product(shipping_class="lithium")
    shopper.add(v)
    r = shopper.checkout(expect=422, address={**TN, "state_code": "35", "pincode": "744101", "city": "Port Blair"})
    assert "Lithium" in r["error"]["message"]


def test_free_shipping_threshold(shopper, product, db):
    limit = store_settings.get(db, "checkout")["free_shipping_above"]
    v = product(price=limit)
    shopper.add(v)
    q = shopper.api("POST", "/checkout/quote", json={"pincode": "641038", "state_code": "33"})
    assert D(q["totals"]["shipping"]) == 0
    s = Shopper()
    s.add(product(price=100))
    assert D(s.api("POST", "/checkout/quote", json={"pincode": "641038", "state_code": "33"})["totals"]["shipping"]) == 60


def test_loyalty_points_earn_and_redeem(customer, product, db, staff):
    from app.services import orders
    from app.services.pricing import points_balance
    c = customer()
    orders.add_points(db, c.user_id, 200, "Test credit", f"t{next(count)}")
    db.commit()
    c.add(product(price=1000, stock=5))
    o = c.checkout(points=100)
    order = get_order(db, o)
    assert order.points_discount == 100 and points_balance(db, c.user_id) == 100
    c.api("POST", f"/orders/{o['order_number']}/cancel", json={"reason": "Changed my mind"})
    db.expire_all()
    assert points_balance(db, c.user_id) == 200
