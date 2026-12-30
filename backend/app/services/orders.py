"""Order state machine. Every status change goes through transition(), which writes the append-only history."""
import secrets
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..india import inr
from ..models import (
    Cart,
    Coupon,
    CouponRedemption,
    LoyaltyTransaction,
    Order,
    OrderStatusHistory,
    Payment,
    Product,
    StockReservation,
    User,
    utcnow,
)
from . import inventory, notify, store_settings

LABELS = {
    "pending_payment": "Pending payment", "payment_failed": "Payment failed", "payment_confirmed": "Payment confirmed",
    "confirmed": "Order confirmed", "processing": "Processing", "packed": "Packed", "ready": "Ready for dispatch",
    "shipped": "Shipped", "in_transit": "In transit", "out_for_delivery": "Out for delivery", "delivered": "Delivered",
    "cancelled": "Cancelled", "return_requested": "Return requested", "return_approved": "Return approved",
    "returned": "Returned", "refund_initiated": "Refund initiated", "refunded": "Refunded",
}
FLOW: dict[str, set[str]] = {
    "pending_payment": {"payment_confirmed", "confirmed", "payment_failed", "cancelled"},
    "payment_failed": {"pending_payment", "payment_confirmed", "cancelled"},
    "payment_confirmed": {"confirmed", "cancelled", "refund_initiated"},
    "confirmed": {"processing", "packed", "cancelled", "refund_initiated"},
    "processing": {"packed", "cancelled", "refund_initiated"},
    "packed": {"ready", "shipped", "cancelled", "refund_initiated"},
    "ready": {"shipped", "cancelled", "refund_initiated"},
    "shipped": {"in_transit", "out_for_delivery", "delivered", "returned"},
    "in_transit": {"out_for_delivery", "delivered", "returned"},
    "out_for_delivery": {"delivered", "in_transit", "returned"},
    "delivered": {"return_requested", "refund_initiated"},
    "return_requested": {"return_approved", "delivered"},
    "return_approved": {"returned", "delivered"},
    "returned": {"refund_initiated", "refunded"},
    "refund_initiated": {"refunded", "delivered", "returned", "cancelled"},
    "cancelled": {"refund_initiated", "payment_confirmed"},  # money can arrive after a hold has lapsed
    "refunded": set(),
}
STAFF_STEPS = {"processing", "packed", "ready"}  # everything else is driven by payments, shipments or returns
UNSHIPPED = {"pending_payment", "payment_failed", "payment_confirmed", "confirmed", "processing", "packed", "ready"}
OPEN = UNSHIPPED - {"pending_payment", "payment_failed"}


def lock(db: Session, order_id: int) -> Order:
    return db.scalars(select(Order).where(Order.id == order_id).with_for_update(of=Order)
                      .execution_options(populate_existing=True)).one()


def new_number(prefix: str) -> str:
    """Date plus random, so numbers do not reveal sales volume and cannot be walked."""
    return f"{prefix}-{utcnow():%y%m%d}-{secrets.token_hex(3).upper()}"


def add_history(db: Session, order: Order, to: str, note: str = "", actor: str = "system", kind: str = "order",
                frm: str | None = None) -> None:
    db.add(OrderStatusHistory(order_id=order.id, kind=kind, from_status=frm if frm is not None else order.status,
                              to_status=to, note=note[:300], actor=actor[:120]))


def transition(db: Session, order: Order, to: str, note: str = "", actor: str = "system") -> bool:
    if order.status == to:
        return False
    if to not in FLOW[order.status]:
        raise ApiError(409, "bad_transition", f"An order that is “{LABELS[order.status]}” cannot move to “{LABELS[to]}”.")
    add_history(db, order, to, note, actor)
    order.status = to
    db.flush()
    return True


def set_payment_status(db: Session, order: Order, status: str, note: str = "") -> None:
    if order.payment_status != status:
        add_history(db, order, status, note, kind="payment", frm=order.payment_status)
        order.payment_status = status


def confirm(db: Session, order: Order, note: str) -> None:
    """Order is real (paid, COD or offline): take the stock once, settle coupon and points, tell the customer."""
    if not inventory.consume(db, order):
        already = db.scalar(select(StockReservation.id).where(StockReservation.order_id == order.id,
                                                             StockReservation.status == "consumed").limit(1))
        if not already:  # paid after the hold lapsed: try to hold again, otherwise flag it for a person
            try:
                with db.begin_nested():
                    inventory.reserve(db, order, 5)
                inventory.consume(db, order)
            except ApiError as e:
                notify.attention(db, order, f"Paid after the stock hold expired. {e.message}")
    for item in order.items:
        if item.product_id:
            db.execute(update(Product).where(Product.id == item.product_id)
                       .values(sold_count=Product.sold_count + item.qty))
    red = db.scalar(select(CouponRedemption).where(CouponRedemption.order_id == order.id))
    if red and red.status != "used":
        if red.status == "released":
            db.execute(update(Coupon).where(Coupon.id == red.coupon_id).values(used_count=Coupon.used_count + 1))
        red.status = "used"
    if order.status in ("pending_payment", "payment_failed", "cancelled", "payment_confirmed"):
        if order.payment_status == "paid":
            transition(db, order, "payment_confirmed", note)
            transition(db, order, "confirmed", "Stock allocated" if not order.attention else order.attention)
        else:
            transition(db, order, "confirmed", note)
    if cart := db.get(Cart, order.shipping_meta.get("cart_id") or 0):
        for i in [i for i in cart.items if not i.saved_for_later]:
            cart.items.remove(i)
        cart.coupon_code = None
    from .invoicing import issue_invoice
    issue_invoice(db, order)
    lines = "\n\n".join(f"{i.qty} × {i.name}" for i in order.items)
    paid = "Payment received." if order.payment_status == "paid" else f"Please keep {inr(order.grand_total)} ready for delivery."
    notify.order_event(db, order, "order_confirmed", f"Order {order.number} is confirmed",
                       f"Thank you, {order.customer_name}. {paid}\n\n{lines}\n\nTotal: {inr(order.grand_total)}",
                       payload={"attach_invoice": order.id})
    how = {"cod": "cash on delivery", "razorpay": "paid online", "offline": "offline payment"}.get(order.payment_method, order.payment_method)
    notify.staff(db, f"order:{order.id}", f"New order {order.number}, {inr(order.grand_total)}", f"{order.customer_name} ordered {sum(i.qty for i in order.items)} items, {how}.\n\n{lines}", f"/admin/orders/{order.number}")


def release_holds(db: Session, order: Order) -> None:
    """Give back stock, coupon use and points for an order that will not go ahead."""
    inventory.release(db, order)
    red = db.scalar(select(CouponRedemption).where(CouponRedemption.order_id == order.id))
    if red and red.status != "released":
        red.status = "released"
        db.execute(update(Coupon).where(Coupon.id == red.coupon_id).values(used_count=Coupon.used_count - 1))
    if order.points_redeemed and order.user_id:
        add_points(db, order.user_id, order.points_redeemed, f"Returned from order {order.number}",
                   f"release:{order.id}", order.id)


def add_points(db: Session, user_id: int, points: int, reason: str, key: str, order_id: int | None = None) -> None:
    from sqlalchemy.dialects.postgresql import insert
    if points:
        db.execute(insert(LoyaltyTransaction).values(user_id=user_id, points=points, reason=reason, dedupe_key=key,
                                                     order_id=order_id).on_conflict_do_nothing(index_elements=["dedupe_key"]))


def cancel(db: Session, order: Order, note: str, actor: str = "system", actor_id: int | None = None) -> None:
    if order.status not in UNSHIPPED:
        raise ApiError(409, "too_late", "This order has already shipped, so it cannot be cancelled. You can return it instead.")
    live = [s for s in order.shipments if s.direction == "forward" and s.status not in ("cancelled",)]
    if live:
        raise ApiError(409, "shipment_exists", "Cancel the shipment first, then cancel the order.")
    inventory.restock_order(db, order, actor_id)
    release_holds(db, order)
    transition(db, order, "cancelled", note, actor)
    extra = " Your refund will be processed separately." if order.payment_status in ("paid", "partially_refunded") else ""
    notify.order_event(db, order, "cancelled", f"Order {order.number} is cancelled", f"{note}{extra}")


def mark_delivered(db: Session, order: Order, note: str, actor: str = "system") -> None:
    if not transition(db, order, "delivered", note, actor):
        return
    order.delivered_at = utcnow()
    if order.payment_method == "cod" and order.payment_status == "pending":
        set_payment_status(db, order, "cod_due", "Delivered. Cash not yet received from the courier")
    notify.order_event(db, order, "delivered", f"Order {order.number} was delivered",
                       "We hope the build goes well. If something is not right, you can request a return from your order page.")
    cfg = store_settings.get(db, "loyalty")
    if not (cfg["enabled"] and order.user_id):
        return
    goods = order.items_total - order.coupon_discount - order.points_discount
    add_points(db, order.user_id, int(goods / 100 * Decimal(str(cfg["earn_per_100"]))), f"Earned on order {order.number}",
               f"earn:{order.id}", order.id)
    user = db.get(User, order.user_id)
    if user and user.referred_by_id and user.referred_by_id != user.id:
        add_points(db, user.referred_by_id, int(cfg["referral_points"]), "A friend's first order", f"referrer:{user.id}")
        add_points(db, user.id, int(cfg["referral_points"]), "Welcome bonus from a referral", f"referee:{user.id}")


def expire_unpaid(db: Session, order: Order) -> None:
    """The payment window closed. A late capture is still honoured in payments.apply_capture."""
    release_holds(db, order)
    transition(db, order, "cancelled", "Payment was not completed in time")


def stale_unpaid(db: Session, limit: int = 50) -> list[int]:
    held = select(StockReservation.order_id).where(StockReservation.status == "held", StockReservation.expires_at < utcnow())
    return list(db.scalars(select(Order.id).where(Order.id.in_(held),
                                                  Order.status.in_(["pending_payment", "payment_failed"])).limit(limit)))


def record_offline_payment(db: Session, order: Order, amount: Decimal, method: str, reference: str, actor: str) -> Payment:
    if amount != order.grand_total:
        raise ApiError(422, "amount_mismatch", f"The amount must match the order total of {inr(order.grand_total)}.")
    if order.payment_status in ("paid", "refunded", "partially_refunded"):
        raise ApiError(409, "already_paid", "This order is already paid.")
    pay = Payment(order_id=order.id, provider="offline", mode="offline", provider_payment_id=f"offline:{order.id}",
                  status="captured", amount=amount, method=method, captured_at=utcnow())
    db.add(pay)
    order.paid_at = utcnow()
    set_payment_status(db, order, "paid", f"{method} received. Reference: {reference or 'none'}. Recorded by {actor}")
    if order.status == "pending_payment":
        confirm(db, order, f"{method} payment recorded")
    db.flush()
    return pay


def reservation_deadline(db: Session) -> timedelta:
    return timedelta(minutes=int(store_settings.get(db, "checkout")["reservation_minutes"]))
