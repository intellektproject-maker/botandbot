"""Razorpay lifecycle. Money is only ever believed when Razorpay's API or a signed webhook says so."""
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import config
from ..errors import ApiError
from ..india import inr
from ..integrations import razorpay_gateway as gateway
from ..models import Order, Payment, PaymentEvent, Refund, ReturnRequest, User, utcnow
from . import inventory, notify, orders, store_settings


def start(db: Session, order: Order) -> dict[str, Any]:
    """Create or reuse the Razorpay order. Called after the internal order is committed, so no row lock spans the call."""
    if order.payment_method != "razorpay" or order.status not in ("pending_payment", "payment_failed"):
        raise ApiError(409, "not_payable", "This order is not waiting for an online payment.")
    pay = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.provider == "razorpay",
                                          Payment.status.in_(["created", "attempted"])).order_by(Payment.id.desc()))
    if not pay:
        try:
            remote = gateway.create_order(order.grand_total, order.number)
        except gateway.GatewayError as e:
            raise ApiError(503, "gateway_error", "Razorpay could not start this payment. Your cart is safe, please try again.") from e
        if remote.get("amount") != gateway.paise(order.grand_total) or remote.get("currency") != "INR":
            raise ApiError(503, "gateway_error", "Razorpay returned an unexpected amount. Please try again.")
        pay = Payment(order_id=order.id, provider_order_id=remote["id"], amount=order.grand_total, mode=config.razorpay_mode)
        db.add(pay)
    if order.status == "payment_failed":
        orders.transition(db, order, "pending_payment", "Customer is retrying the payment")
    inventory.extend_hold(db, order, int(store_settings.get(db, "checkout")["reservation_minutes"]))
    db.commit()
    return {"key_id": config.razorpay_key_id, "razorpay_order_id": pay.provider_order_id, "amount": gateway.paise(pay.amount),
            "currency": "INR", "mode": pay.mode, "order_number": order.number,
            "prefill": {"name": order.customer_name, "email": order.email, "contact": order.phone}}


def apply_remote(db: Session, pay: Payment, remote: dict[str, Any], source: str) -> str:
    """Apply an authoritative payment object. Safe to call any number of times, in any order."""
    order = orders.lock(db, pay.order_id)
    db.refresh(pay, with_for_update={"of": Payment})
    pay.last_checked_at = utcnow()
    if remote.get("order_id") != pay.provider_order_id:
        raise ApiError(400, "payment_mismatch", "That payment belongs to a different order.")
    status = remote.get("status")
    if status in ("captured", "refunded"):
        if remote.get("amount") != gateway.paise(pay.amount) or remote.get("currency") != "INR":
            notify.attention(db, order, f"Razorpay reports a different amount for {remote.get('id')}. Check before shipping.")
            db.commit()
            raise ApiError(400, "amount_mismatch", "The paid amount does not match this order. Our team has been alerted.")
        if pay.status == "captured" and pay.provider_payment_id != remote["id"]:
            notify.attention(db, order, f"A second payment {remote['id']} was captured for this order. Refund the duplicate.")
        elif pay.status != "captured":
            pay.status, pay.provider_payment_id = "captured", remote["id"]
            pay.method, pay.captured_at, pay.error = remote.get("method") or "", utcnow(), ""
            order.paid_at = utcnow()
            orders.set_payment_status(db, order, "paid", f"Razorpay {remote['id']} via {source}")
            orders.confirm(db, order, f"Payment {remote['id']} captured")
    elif status == "authorized" and pay.status != "captured":
        pay.status = "authorized"
        orders.set_payment_status(db, order, "authorized", f"Razorpay {remote['id']} authorised, awaiting capture")
    elif status == "failed" and pay.status not in ("captured", "authorized"):
        pay.status = "attempted"  # the Razorpay order stays open, so the customer can try again
        pay.error = (remote.get("error_description") or "Payment failed")[:300]
        orders.set_payment_status(db, order, "failed", pay.error)
        if order.status == "pending_payment":
            orders.transition(db, order, "payment_failed", pay.error)
            notify.order_event(db, order, "payment_failed", f"Payment for {order.number} did not go through",
                               "No order has been placed yet. Your items are held for a short time, so you can try again.",
                               key=remote.get("id", ""))
    db.commit()
    return pay.status


def verify(db: Session, order: Order, payment_id: str, signature: str) -> str:
    """The browser says it paid. Check the signature, then ask Razorpay."""
    pay = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.provider == "razorpay")
                    .order_by(Payment.id.desc()))
    if not pay or not gateway.checkout_signature_ok(pay.provider_order_id, payment_id, signature):
        raise ApiError(400, "bad_signature", "We could not verify this payment. If money was deducted, it will be reconciled automatically.")
    try:
        remote = gateway.fetch_payment(payment_id)
        if remote.get("status") == "authorized":
            remote = gateway.capture(payment_id, gateway.paise(pay.amount))
    except gateway.GatewayError:
        return "pending"  # the webhook or the reconciler will finish this
    return apply_remote(db, pay, remote, "checkout")


def handle_webhook(db: Session, raw: bytes, body: dict[str, Any], signature: str, event_id: str) -> str:
    if not gateway.webhook_signature_ok(raw, signature):
        raise ApiError(400, "bad_signature", "Invalid signature.")
    kind = str(body.get("event", ""))[:60]
    inserted = db.scalar(insert(PaymentEvent).values(event_id=event_id[:80], event_type=kind, payload=body, source="webhook",
                                                     status="received", error="")
                         .on_conflict_do_nothing(index_elements=["event_id"]).returning(PaymentEvent.id))
    db.commit()
    event = db.scalar(select(PaymentEvent).where(PaymentEvent.event_id == event_id[:80]))
    if not inserted and event.status in ("processed", "ignored"):
        return "duplicate"
    try:
        event.status = "processed" if _dispatch(db, event, body) else "ignored"
        event.error = ""
        db.commit()
    except ApiError as e:
        db.rollback()
        event = db.get(PaymentEvent, event.id)
        event.status, event.error = "failed", e.message[:300]
        db.commit()
    return event.status


def _dispatch(db: Session, event: PaymentEvent, body: dict[str, Any]) -> bool:
    payload = body.get("payload", {})
    if event.event_type.startswith("refund."):
        entity = payload.get("refund", {}).get("entity", {})
        return _apply_refund(db, entity)
    entity = payload.get("payment", {}).get("entity", {})
    if not entity.get("order_id"):
        return False
    pay = db.scalar(select(Payment).where(Payment.provider_order_id == entity["order_id"]))
    if not pay:
        return False
    event.payment_id = pay.id
    db.commit()
    if event.event_type in ("payment.captured", "order.paid", "payment.authorized", "payment.failed"):
        apply_remote(db, pay, entity, "webhook")
        return True
    return False


def reconcile(db: Session, older_than_minutes: int = 5, limit: int = 50) -> int:
    """Ask Razorpay about payments we have not heard back on: closed tabs, lost webhooks, slow UPI."""
    if not gateway.enabled():
        return 0
    now, fixed = utcnow(), 0
    rows = db.scalars(select(Payment).where(
        Payment.provider == "razorpay", Payment.status.in_(["created", "attempted", "authorized"]),
        Payment.created_at < now - timedelta(minutes=older_than_minutes), Payment.created_at > now - timedelta(days=7),
        (Payment.last_checked_at.is_(None)) | (Payment.last_checked_at < now - timedelta(minutes=older_than_minutes)))
        .order_by(Payment.last_checked_at.nulls_first()).limit(limit)).all()
    for pay in rows:
        try:
            remotes = gateway.order_payments(pay.provider_order_id)
        except gateway.GatewayError:
            continue
        best = next((r for s in ("captured", "authorized", "failed") for r in remotes if r.get("status") == s), None)
        if not best:
            pay.last_checked_at = now
            db.commit()
            continue
        try:
            if best["status"] == "authorized":
                best = gateway.capture(best["id"], gateway.paise(pay.amount))
            fixed += apply_remote(db, pay, best, "reconciliation") == "captured"
        except (ApiError, gateway.GatewayError):
            db.rollback()
    return fixed


# --- refunds -------------------------------------------------------------------------------------------------------
def refund(db: Session, order_id: int, amount: Decimal, reason: str, actor: User, key: str,
           return_id: int | None = None) -> Refund:
    order = orders.lock(db, order_id)
    existing = db.scalar(select(Refund).where(Refund.idempotency_key == key))
    if existing:
        return existing
    if return_id is not None:
        ret = db.get(ReturnRequest, return_id)
        if not ret or ret.order_id != order.id:
            raise ApiError(422, "bad_return", "That return does not belong to this order.")
    pay = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.status == "captured").with_for_update())
    if not pay:
        raise ApiError(409, "nothing_to_refund", "There is no captured payment on this order.")
    if db.scalar(select(Refund.id).where(Refund.payment_id == pay.id, Refund.status == "unknown")):
        raise ApiError(409, "refund_unknown", "An earlier refund is still being checked with Razorpay. Try again in a few minutes.")
    available = pay.amount - pay.refunded_amount
    if amount <= 0 or amount > available:
        raise ApiError(422, "refund_amount", f"Enter an amount up to {inr(available)}.")
    row = Refund(order_id=order.id, payment_id=pay.id, amount=amount, reason=reason[:300], idempotency_key=key,
                 created_by_id=actor.id, return_id=return_id)
    db.add(row)
    pay.refunded_amount += amount  # claim the money before calling out, so a parallel refund cannot exceed the payment
    db.commit()
    if pay.provider == "offline":
        _settle(db, row, "processed")
        return row
    try:
        remote = gateway.refund(pay.provider_payment_id, amount, f"RF{row.id}")
    except gateway.GatewayError as e:
        if e.definite:
            _settle(db, row, "failed", str(e))
            raise ApiError(503, "refund_rejected", f"Razorpay rejected this refund: {e}") from e
        row.status, row.error = "unknown", str(e)[:300]
        db.commit()
        return row
    row.provider_refund_id = remote["id"]
    db.commit()
    _settle(db, row, "processed" if remote.get("status") == "processed" else "pending")
    return row


def _settle(db: Session, row: Refund, status: str, error: str = "") -> None:
    order = orders.lock(db, row.order_id)
    db.refresh(row, with_for_update=True)
    if row.status in ("processed", "failed"):
        db.commit()
        return
    pay = db.get(Payment, row.payment_id, with_for_update=True, populate_existing=True)
    row.status, row.error = status, error[:300]
    if status == "failed":
        pay.refunded_amount -= row.amount
        notify.attention(db, order, f"Refund of {inr(row.amount)} failed: {error}")
        db.commit()
        return
    full = pay.refunded_amount >= pay.amount
    orders.set_payment_status(db, order, "refunded" if full else "partially_refunded",
                              f"Refund of {inr(row.amount)} {status}")
    if full and order.status != "refunded":
        for step in ("refund_initiated", *(("refunded",) if status == "processed" else ())):
            if order.status != step and step in orders.FLOW[order.status]:
                orders.transition(db, order, step, f"Refund of {inr(row.amount)}")
    if row.return_id and (ret := db.get(ReturnRequest, row.return_id)):
        ret.status = "refunded"
    from .invoicing import issue_credit_note
    issue_credit_note(db, order, row)
    notify.order_event(db, order, f"refund_{status}", f"Refund of {inr(row.amount)} for {order.number}",
                       "Your refund has been issued to the original payment method. Banks usually take 5 to 7 working days."
                       if pay.provider == "razorpay" else "Your refund has been recorded.", key=str(row.id))
    db.commit()


def _apply_refund(db: Session, entity: dict[str, Any]) -> bool:
    ref = str((entity.get("notes") or {}).get("reference", "")) if isinstance(entity.get("notes"), dict) else ""
    row = db.scalar(select(Refund).where(Refund.provider_refund_id == entity.get("id")))
    if not row and ref.startswith("RF") and ref[2:].isdigit():
        row = db.get(Refund, int(ref[2:]))
        if row and row.provider_refund_id not in (None, entity.get("id")):
            row = None
    if not row:
        return False
    row.provider_refund_id = entity["id"]
    db.commit()
    status = entity.get("status")
    if status in ("processed", "failed"):
        _settle(db, row, status, "Razorpay reported a failure" if status == "failed" else "")
    return True


def reconcile_refunds(db: Session) -> int:
    done = 0
    if not gateway.enabled():
        return 0
    for row in db.scalars(select(Refund).where(Refund.status.in_(["unknown", "pending"]),
                                               Refund.updated_at < utcnow() - timedelta(minutes=2)).limit(50)).all():
        pay = db.get(Payment, row.payment_id)
        if pay.provider != "razorpay":
            continue
        try:
            remote = gateway.payment_refunds(pay.provider_payment_id)
        except gateway.GatewayError:
            continue
        match = next((r for r in remote if r.get("id") == row.provider_refund_id
                      or (r.get("notes") or {} if isinstance(r.get("notes"), dict) else {}).get("reference") == f"RF{row.id}"), None)
        if match:
            done += _apply_refund(db, match)
        elif row.status == "unknown":
            _settle(db, row, "failed", "Razorpay has no record of this refund, so it is safe to try again")
            done += 1
    return done
