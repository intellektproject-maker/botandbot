from datetime import timedelta
from decimal import Decimal

from conftest import KA, Shopper, count, doubles, get_order, levels, warehouse
from sqlalchemy import select, update

from app.models import CreditNote, Invoice, Order, ReturnItem, ReturnRequest, Shipment
from app.services import store_settings
from app.services.invoicing import credit_note_pdf

state = doubles.state
BOX = {"weight_g": 400, "length_cm": 15, "width_cm": 10, "height_cm": 6}


def live(db):
    store_settings.save(db, "shipping", {"provider": "shiprocket"})
    db.commit()


def off(db):
    store_settings.save(db, "shipping", {"provider": "manual"})
    db.commit()


def shipped(shopper, staff, v, **kw):
    o = shopper.buy(v, **kw)
    s = staff()
    r = s.api("POST", f"/admin/orders/{o['order_number']}/ship", json={"provider": "manual", "courier": "Test Post", "awb": f"M{next(count)}", "tracking_url": "https://example.com/t", **BOX})
    return o, s, r["order"]["shipments"][0]["id"]


def track(s, sid, status, expect=200):
    return s.api("POST", f"/admin/shipments/{sid}/track", expect, json={"status": status})


def test_pin_check_uses_store_rates_without_inventing_dates(shopper):
    r = shopper.api("POST", "/shipping/check", json={"pincode": "641038"})
    assert r["serviceable"] and r["methods"][0]["eta_text"] == "" and r["methods"][0]["source"] == "store"
    shopper.api("POST", "/shipping/check", 422, json={"pincode": "12"})


def test_carrier_rates_and_fallback(shopper, db):
    live(db)
    try:
        r = shopper.api("POST", "/shipping/check", json={"pincode": "560001"})
        assert [m["price"] for m in r["methods"]] == ["72.50", "118.00"] or [Decimal(str(m["price"])) for m in r["methods"]] == [Decimal("72.5"), Decimal(118)]
        assert r["methods"][0]["source"] == "carrier" and r["methods"][0]["eta_text"] == "Jan 05, 2027"
        state.serviceable = False
        assert shopper.api("POST", "/shipping/check", json={"pincode": "560001"})["serviceable"] is False
        state.serviceable, state.courier_down = True, True
        r = shopper.api("POST", "/shipping/check", json={"pincode": "560001"})
        assert r["serviceable"] and r["notice"] and r["methods"][0]["source"] == "store" and not r["methods"][0]["eta_text"]
    finally:
        off(db)


def test_shiprocket_shipment_label_and_webhook(shopper, product, staff, db):
    o = shopper.buy(product(), address=KA)
    s = staff("Operations")
    r = s.api("POST", f"/admin/orders/{o['order_number']}/ship", json={"provider": "shiprocket", **BOX})
    ship = r["order"]["shipments"][0]
    assert ship["awb"].startswith("TST") and ship["label_url"] and not r["warnings"]
    s.api("POST", f"/admin/orders/{o['order_number']}/ship", 409, json={"provider": "shiprocket", **BOX})
    s.api("POST", f"/admin/shipments/{ship['id']}/track", 409, json={"status": "delivered"})  # staff cannot invent a carrier status
    hook = Shopper()
    body = {"awb": ship["awb"], "current_status": "DELIVERED", "scans": [{"date": "2026-12-28 10:00:00", "activity": "Delivered", "location": "Bengaluru", "sr-status-label": "DELIVERED"}]}
    hook.api("POST", "/webhooks/shipping", 401, json=body, headers={"x-api-key": "wrong"})
    for _ in range(2):
        hook.api("POST", "/webhooks/shipping", json=body, headers={"x-api-key": "ship-token"})
    order = get_order(db, o)
    assert order.status == "delivered" and order.delivered_at
    assert len(shopper.order(o)["shipments"][0]["events"]) == 1
    hook.api("POST", "/webhooks/shipping", json={**body, "current_status": "IN TRANSIT"}, headers={"x-api-key": "ship-token"})
    assert get_order(db, o).status == "delivered"  # an old scan cannot move it back


def test_manual_shipment_timeline(shopper, product, staff, db):
    o, s, sid = shipped(shopper, staff, product())
    for step, expected in (("shipped", "shipped"), ("in_transit", "in_transit"), ("out_for_delivery", "out_for_delivery"), ("delivered", "delivered")):
        track(s, sid, step)
        assert get_order(db, o).status == expected
    assert [t["status"] for t in shopper.order(o)["timeline"]][-1] == "delivered"


def test_failed_delivery_and_return_to_origin(shopper, product, staff, db):
    o, s, sid = shipped(shopper, staff, product())
    track(s, sid, "shipped")
    track(s, sid, "ndr")
    assert "Delivery attempt failed" in get_order(db, o).attention
    s.api("POST", f"/admin/shipments/{sid}/ndr", json={"action": "re-attempt", "comment": "Customer will be home"})
    assert get_order(db, o).attention == ""
    track(s, sid, "rto")
    track(s, sid, "rto_delivered")
    assert get_order(db, o).attention


def test_parcel_limits(shopper, product, staff):
    o = shopper.buy(product())
    staff().api("POST", f"/admin/orders/{o['order_number']}/ship", 422, json={"provider": "manual", "courier": "x", "awb": "y", **BOX, "weight_g": 90000})


def test_cancel_before_payment_frees_stock(shopper, product, db):
    v = product(stock=3)
    shopper.add(v, 2)
    o = shopper.checkout()
    r = shopper.api("POST", f"/orders/{o['order_number']}/cancel", json={"reason": "Ordered by mistake"}, headers={"X-Order-Token": o["access_token"]})
    assert r["status"] == "cancelled" and levels(db, v) == (3, 0)


def test_paid_cancellation_needs_approval_and_restocks(shopper, product, staff, db):
    v = product(stock=3)
    o = shopper.buy(v)
    r = shopper.api("POST", f"/orders/{o['order_number']}/cancel", json={"reason": "No longer needed"}, headers={"X-Order-Token": o["access_token"]})
    assert r["cancel_pending"] and r["status"] == "confirmed" and levels(db, v) == (2, 0)
    s = staff()
    row = next(x for x in s.api("GET", "/admin/returns")["items"] if x["order"] == o["order_number"])
    s.api("POST", f"/admin/returns/{row['id']}/decide", json={"approve": True})
    assert get_order(db, o).status in ("cancelled", "refund_initiated", "refunded") and levels(db, v) == (3, 0)


def test_return_receive_and_refund(shopper, product, staff, db):
    v = product(price=500, stock=5)
    o, s, sid = shipped(shopper, staff, v, qty=2)
    item = shopper.order(o)["items"][0]["id"]
    token = {"X-Order-Token": o["access_token"]}
    path = f"/orders/{o['order_number']}/return"
    shopper.api("POST", path, 409, json={"items": [{"order_item_id": item, "qty": 1}], "reason": "Too early to return"}, headers=token)
    track(s, sid, "delivered")
    shopper.api("POST", path, 422, json={"items": [{"order_item_id": item, "qty": 3}], "reason": "More than I bought"}, headers=token)
    shopper.api("POST", path, 201, json={"items": [{"order_item_id": item, "qty": 1}], "reason": "Does not work"}, headers=token)
    row = next(x for x in s.api("GET", "/admin/returns")["items"] if x["order"] == o["order_number"])
    s.api("POST", f"/admin/returns/{row['id']}/decide", json={"approve": True})
    got = s.api("POST", f"/admin/returns/{row['id']}/receive", json={"warehouse_id": warehouse(db).id, "items": {str(row["items"][0]["id"]): "damaged"}})
    assert got["status"] == "received" and levels(db, v)[0] == 3  # damaged goods do not go back on sale
    s.api("POST", f"/admin/orders/{o['order_number']}/refund", json={"amount": "500", "reason": "Returned item", "return_id": row["id"]}, headers={"Idempotency-Key": "return-refund-1"})
    assert get_order(db, o).payment_status == "partially_refunded"


def test_credit_note_shows_the_discount_of_the_returned_item(shopper, product, staff, db):
    s = staff()
    code = f"BACK{next(count)}"
    s.api("POST", "/admin/r/coupons", 201, json={"code": code, "kind": "percent", "value": "10", "is_active": True})
    shopper.add(product(price=150), 3)
    shopper.api("PUT", "/cart/coupon", json={"code": code})
    o = shopper.checkout()
    shopper.verify(o, doubles.state.pay(o["payment"]["razorpay_order_id"]))
    order = get_order(db, o)
    back = ReturnRequest(number=f"RT-{code}", order_id=order.id, reason="Does not turn", status="received", items=[ReturnItem(order_item_id=order.items[0].id, qty=1)])
    db.add(back)
    db.commit()
    s.api("POST", f"/admin/orders/{order.number}/refund", json={"amount": "135", "reason": "Does not turn", "return_id": back.id}, headers={"Idempotency-Key": f"return-{code}"})
    note = db.scalar(select(CreditNote).join(Invoice).where(Invoice.order_id == order.id))
    line = note.snapshot["lines"][0]
    assert (line["qty"], line["unit_price"], line["discount"], line["total"]) == (1, "150.00", "15.00", "135.00")
    assert credit_note_pdf(note).startswith(b"%PDF")


def test_return_window_closes(shopper, product, staff, db):
    o, s, sid = shipped(shopper, staff, product())
    track(s, sid, "delivered")
    db.execute(update(Order).where(Order.number == o["order_number"]).values(delivered_at=get_order(db, o).delivered_at - timedelta(days=30)))
    db.commit()
    item = shopper.order(o)["items"][0]["id"]
    shopper.api("POST", f"/orders/{o['order_number']}/return", 409, json={"items": [{"order_item_id": item, "qty": 1}], "reason": "Changed my mind"}, headers={"X-Order-Token": o["access_token"]})


def test_pdfs(shopper, product, staff):
    o = shopper.buy(product(), address=KA)
    r = shopper.get(f"/api/v1/orders/{o['order_number']}/invoice", headers={"X-Order-Token": o["access_token"]})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    from io import BytesIO

    from pypdf import PdfReader
    text = "".join(p.extract_text() for p in PdfReader(BytesIO(r.content)).pages)
    assert "IGST" in text and o["order_number"] in text and "₹" in text
    assert staff().get(f"/api/v1/admin/orders/{o['order_number']}/packing-slip").content.startswith(b"%PDF")


def test_guest_tracking_hides_personal_details(shopper, product, db):
    o = shopper.buy(product())
    r = Shopper().api("POST", "/orders/track", json={"number": o["order_number"].lower(), "email": "GUEST@example.com"})
    assert r["status"] == "confirmed" and "shipping_address" not in r and "phone" not in r and "grand_total" not in r
    Shopper().api("POST", "/orders/track", 404, json={"number": o["order_number"], "email": "other@example.com"})


def test_orders_are_private(shopper, customer, product):
    o = shopper.buy(product())
    stranger = customer()
    for path in (f"/orders/{o['order_number']}", f"/orders/{o['order_number']}/invoice"):
        stranger.api("GET", path, 404)
        stranger.api("GET", path, 404, headers={"X-Order-Token": "guess"})
    stranger.api("POST", f"/orders/{o['order_number']}/cancel", 404, json={"reason": "Not mine"})
    stranger.api("POST", f"/payments/{o['order_number']}/start", 404)


def test_guest_order_joins_the_account_only_after_verification(shopper, product, customer, db):
    from app.models import User
    c = customer(verified=False)
    shopper.email = c.email
    o = shopper.buy(product())
    assert c.api("GET", "/orders")["total"] == 0
    assert db.get(User, c.user_id).email_verified_at is None
    assert get_order(db, o).user_id is None


def test_tracking_poll(shopper, product, staff, db):
    from app.workers.jobs import poll_tracking
    o = shopper.buy(product())
    staff().api("POST", f"/admin/orders/{o['order_number']}/ship", json={"provider": "shiprocket", **BOX})
    oid = get_order(db, o).id
    db.execute(update(Shipment).where(Shipment.order_id == oid).values(updated_at=get_order(db, o).created_at - timedelta(hours=5)))
    db.commit()
    assert poll_tracking() >= 1
    assert get_order(db, o).status == "in_transit"
    assert db.scalar(select(Shipment.status).where(Shipment.order_id == oid)) == "in_transit"
def test_order_email_goes_out_over_https_with_the_invoice(shopper, product, db, monkeypatch):
    """The Resend route, against a stand-in. The key travels in a header only, and a repeat uses the same key so nobody gets the email twice."""
    import base64

    from app.config import config
    from app.models import Notification
    from app.services import store_settings
    from app.workers import jobs
    o, calls = shopper.buy(product()), []

    class Reply:
        def raise_for_status(self):
            pass
    monkeypatch.setattr(config, "resend_api_key", "re_test")
    monkeypatch.setattr(jobs.httpx, "post", lambda url, **kw: calls.append((url, kw)) or Reply())
    n = db.scalar(select(Notification).where(Notification.channel == "email", Notification.template == "order_confirmed", Notification.dedupe_key.like(f"%order:{get_order(db, o).id}:%")))
    assert jobs._email(db, n) and jobs._email(db, n)
    (url, first), (_, second) = calls
    assert url == "https://api.resend.com/emails" and first["json"]["to"] == [n.recipient] and "re_test" not in str(first["json"])
    assert base64.b64decode(first["json"]["attachments"][0]["content"]).startswith(b"%PDF")
    assert first["json"]["reply_to"] == store_settings.get(db, "contact")["email"]  # no-one reads the sender address
    assert first["headers"]["Idempotency-Key"] == second["headers"]["Idempotency-Key"]
