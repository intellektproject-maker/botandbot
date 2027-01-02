import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

from conftest import Shopper, doubles, get_order, levels
from sqlalchemy import func, select, update

from app.models import CreditNote, Invoice, Notification, Payment, PaymentEvent, Refund, StockReservation, utcnow
from app.services import payments
from app.workers.jobs import expire_orders

state = doubles.state


def hook(raw: bytes, sig: str, event_id: str = "evt_1", expect: int = 200):
    s = Shopper()
    s.headers.pop("X-CSRF-Token")  # Razorpay has no cookie and no CSRF token
    return s.api("POST", "/webhooks/razorpay", expect, content=raw, headers={"X-Razorpay-Signature": sig, "x-razorpay-event-id": event_id, "Content-Type": "application/json"})


def pending(shopper, product, **kw):
    v = product(**kw)
    shopper.add(v)
    o = shopper.checkout()
    return v, o, o["payment"]["razorpay_order_id"]


def test_valid_payment_confirms_once(shopper, product, db):
    v, o, rid = pending(shopper, product)
    assert get_order(db, o).status == "pending_payment" and levels(db, v) == (10, 1)
    proof = state.pay(rid)
    assert shopper.verify(o, proof)["payment"] == "captured"
    shopper.verify(o, proof)
    order = get_order(db, o)
    assert (order.status, order.payment_status) == ("confirmed", "paid") and levels(db, v) == (9, 0)
    assert db.scalar(select(func.count()).select_from(Invoice).where(Invoice.order_id == order.id)) == 1
    assert db.scalar(select(func.count()).select_from(Notification).where(Notification.dedupe_key.like(f"email:order:{order.id}:order_confirmed%"))) == 1
    assert shopper.api("GET", "/cart")["count"] == 0


def test_forged_signature_is_refused(shopper, product, db):
    _, o, rid = pending(shopper, product)
    proof = state.pay(rid)
    shopper.verify(o, {**proof, "razorpay_signature": "0" * 64}, expect=400)
    shopper.verify(o, {**proof, "razorpay_payment_id": "pay_someoneelse"}, expect=400)
    assert get_order(db, o).payment_status == "pending"


def test_payment_from_a_cheaper_order_cannot_be_reused(shopper, product, db):
    _, cheap, rid = pending(shopper, product, price=10)
    proof = state.pay(rid)
    s = Shopper()
    _, dear, _ = pending(s, product, price=5000)
    s.verify(dear, proof, expect=400)
    assert get_order(db, dear).payment_status == "pending"


def test_wrong_amount_is_flagged_not_paid(shopper, product, db):
    _, o, rid = pending(shopper, product)
    shopper.verify(o, state.pay(rid, amount=100), expect=400)
    order = get_order(db, o)
    assert order.payment_status == "pending" and "different amount" in order.attention


def test_browser_claim_without_gateway_confirmation_stays_pending(shopper, product, db):
    _, o, rid = pending(shopper, product)
    proof = state.pay(rid)
    state.fail["payments/pay_"] = 500
    assert shopper.verify(o, proof)["payment"] == "pending"
    assert get_order(db, o).payment_status == "pending"
    db.execute(update(Payment).values(created_at=utcnow() - timedelta(minutes=10), last_checked_at=None).where(Payment.provider_order_id == rid))
    db.commit()
    payments.reconcile(db)
    assert get_order(db, o).payment_status == "paid"


def test_webhook_alone_confirms_and_replay_is_ignored(shopper, product, db):
    v, o, rid = pending(shopper, product)
    raw, sig = state.event("payment.captured", state.pay(rid)["razorpay_payment_id"])
    assert hook(raw, sig, "evt_a")["result"] == "processed"
    assert hook(raw, sig, "evt_a")["result"] == "duplicate"
    hook(raw, sig, "evt_b")  # same news under a new event id
    assert levels(db, v) == (9, 0) and get_order(db, o).status == "confirmed"
    assert db.scalar(select(func.count()).select_from(PaymentEvent).where(PaymentEvent.event_id == "evt_a")) == 1


def test_webhook_and_browser_race(shopper, product, db):
    v, o, rid = pending(shopper, product)
    proof = state.pay(rid)
    raw, sig = state.event("payment.captured", proof["razorpay_payment_id"])
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(hook, raw, sig, f"evt_r{i}") for i in range(4)] + [pool.submit(shopper.verify, o, proof) for _ in range(2)]
        [j.result() for j in jobs]
    assert levels(db, v) == (9, 0)
    assert db.scalar(select(func.count()).select_from(Invoice).where(Invoice.order_id == get_order(db, o).id)) == 1


def test_bad_webhook_signature(shopper, product, db):
    _, o, rid = pending(shopper, product)
    raw, sig = state.event("payment.captured", state.pay(rid)["razorpay_payment_id"])
    hook(raw + b" ", sig, "evt_x", expect=400)
    hook(raw, "", "evt_x", expect=400)
    assert not db.scalar(select(PaymentEvent.id).where(PaymentEvent.event_id == "evt_x")) and get_order(db, o).payment_status == "pending"


def test_unknown_webhooks_are_accepted_and_ignored():
    raw = json.dumps({"event": "invoice.paid", "payload": {}}).encode()
    import hashlib
    import hmac
    assert hook(raw, hmac.new(doubles.HOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest(), "evt_u")["result"] == "ignored"


def test_failed_then_retry(shopper, product, db):
    _, o, rid = pending(shopper, product)
    raw, sig = state.event("payment.failed", state.pay(rid, "failed")["razorpay_payment_id"])
    hook(raw, sig, "evt_f")
    assert get_order(db, o).status == "payment_failed"
    again = shopper.api("POST", f"/payments/{o['order_number']}/start", headers={"X-Order-Token": o["access_token"]})
    assert again["razorpay_order_id"] == rid
    shopper.verify(o, state.pay(rid))
    assert get_order(db, o).status == "confirmed"


def test_late_failure_does_not_undo_a_paid_order(shopper, product, db):
    _, o, rid = pending(shopper, product)
    failed = state.pay(rid, "failed")["razorpay_payment_id"]
    shopper.verify(o, state.pay(rid))
    hook(*state.event("payment.failed", failed), "evt_late")
    assert get_order(db, o).payment_status == "paid"


def test_authorised_payment_is_captured(shopper, product, db):
    _, o, rid = pending(shopper, product)
    assert shopper.verify(o, state.pay(rid, "authorized"))["payment"] == "captured"


def test_paid_after_the_hold_expired(shopper, product, db):
    v, o, rid = pending(shopper, product, stock=1)
    db.execute(update(StockReservation).where(StockReservation.order_id == get_order(db, o).id).values(expires_at=utcnow() - timedelta(minutes=1)))
    db.commit()
    expire_orders()
    other = Shopper()
    other.buy(v)
    hook(*state.event("payment.captured", state.pay(rid)["razorpay_payment_id"]), "evt_after")
    order = get_order(db, o)
    assert order.payment_status == "paid" and order.attention.startswith("Paid after the stock hold expired") and levels(db, v) == (0, 0)


def test_second_payment_for_one_order_is_flagged(shopper, product, db):
    _, o, rid = pending(shopper, product)
    shopper.verify(o, state.pay(rid))
    hook(*state.event("payment.captured", state.pay(rid)["razorpay_payment_id"]), "evt_second")
    assert "Refund the duplicate" in get_order(db, o).attention


def refund(s, o, amount, key="refund-key-1", expect=200, **kw):
    return s.api("POST", f"/admin/orders/{o['order_number']}/refund", expect, json={"amount": str(amount), "reason": "Test refund", **kw}, headers={"Idempotency-Key": key})


def test_partial_then_full_refund_with_credit_notes(shopper, product, staff, db):
    o = shopper.buy(product(price=1000))
    s = staff("Finance")
    refund(s, o, 300, "rk-000001")
    refund(s, o, 300, "rk-000001")  # the same click twice
    order = get_order(db, o)
    assert order.payment_status == "partially_refunded" and len(state.refunds) == 1
    refund(s, o, 5000, "rk-000002", expect=422)
    refund(s, o, order.grand_total - 300, "rk-000003")
    assert get_order(db, o).payment_status == "refunded"
    notes = db.scalars(select(CreditNote).join(Invoice).where(Invoice.order_id == order.id)).all()
    assert sum(n.total for n in notes) == order.grand_total
    assert all(n.taxable_value + n.cgst + n.sgst + n.igst == n.total for n in notes)


def test_parallel_refunds_cannot_exceed_the_payment(shopper, product, staff, db):
    o = shopper.buy(product(price=1000))
    s = staff("Finance")
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda i: s.request("POST", f"/api/v1/admin/orders/{o['order_number']}/refund", json={"amount": "600", "reason": "Race"}, headers={"Idempotency-Key": f"race-refund-{i}"}).status_code, range(4)))
    assert codes.count(200) == 1, codes
    assert sum(r["amount"] for r in state.refunds.values()) == 60000


def test_refund_with_unknown_outcome_is_not_repeated(shopper, product, staff, db):
    o = shopper.buy(product(price=1000))
    s = staff("Finance")
    state.fail["/refund"] = 500
    refund(s, o, 1000, "rk-unknown-1")
    row = db.scalar(select(Refund).order_by(Refund.id.desc()))
    assert row.status == "unknown"
    refund(s, o, 1000, "rk-unknown-2", expect=409)
    db.execute(update(Refund).where(Refund.id == row.id).values(updated_at=utcnow() - timedelta(minutes=5)))
    db.commit()
    payments.reconcile_refunds(db)
    db.expire_all()
    assert db.get(Refund, row.id).status == "failed"  # Razorpay had no record, so it may be tried again
    refund(s, o, 1000, "rk-unknown-3")


def test_rejected_refund_returns_the_balance(shopper, product, staff, db):
    o = shopper.buy(product(price=1000))
    state.fail["/refund"] = 400
    refund(staff("Finance"), o, 1000, "rk-reject-1", expect=503)
    pay = db.scalar(select(Payment).where(Payment.order_id == get_order(db, o).id))
    assert pay.refunded_amount == Decimal(0)


def test_only_finance_can_refund(shopper, product, staff):
    o = shopper.buy(product())
    for role in ("Support", "Operations", "Marketing", "Catalogue manager"):
        refund(staff(role), o, 1, "rk-denied-1", expect=403)
    refund(shopper, o, 1, "rk-denied-2", expect=401)


def test_no_secret_reaches_a_response(shopper, product, staff):
    v = product()
    shopper.add(v)
    o = shopper.checkout()
    s = staff()
    for body in (json.dumps(o), s.get("/api/v1/admin/setup").text, s.get("/api/v1/admin/settings").text, shopper.get("/api/v1/store").text):
        assert doubles.KEY_SECRET not in body and doubles.HOOK_SECRET not in body and "ship-token" not in body


def test_a_refused_start_tells_the_shopper_and_the_log_why(shopper, product, caplog):
    shopper.add(product(price=500))
    state.fail["/orders"] = 400
    with caplog.at_level("ERROR", logger="shop.payments"):
        answer = shopper.checkout(expect=503)  # not 502: Cloudflare would replace the message with its own page
    assert answer["error"]["code"] == "gateway_error"
    assert "Simulated failure" in caplog.text and "double-key-secret" not in caplog.text


def test_pasted_keys_lose_spaces_and_a_wrong_key_turns_payment_off():
    from app.config import Config
    keys = {"razorpay_key_secret": "s", "razorpay_webhook_secret": "w", "razorpay_base_url": ""}
    good = Config(razorpay_key_id=" rzp_test_abc\n", **keys)
    assert (good.razorpay_key_id, good.razorpay_mode) == ("rzp_test_abc", "test")
    assert Config(razorpay_key_id="something-else", **keys).razorpay_mode == "wrong"
