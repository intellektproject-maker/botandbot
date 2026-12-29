"""Turns a cart (or an approved quotation) into an order. Prices, stock, tax and shipping are all recomputed here."""
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..integrations import razorpay_gateway
from ..models import Address, Cart, CouponRedemption, Order, OrderItem, User
from ..security.core import new_token, sha256
from . import carts, inventory, orders, pricing, shipping, store_settings


def payment_methods(db: Session, cod_ok: bool) -> list[dict[str, Any]]:
    from ..config import config
    out = []
    if razorpay_gateway.enabled():
        out.append({"code": "razorpay", "name": "UPI, cards, net banking and wallets", "mode": config.razorpay_mode})
    if cod_ok:
        fee = store_settings.get(db, "checkout")["cod_fee"]
        out.append({"code": "cod", "name": "Cash on delivery", "mode": "offline", "fee": fee})
    return out


def quote(db: Session, cart: Cart | None, user: User | None, *, pincode: str, state_code: str, email: str | None, method: str | None,
          payment_method: str, points: int = 0, lock: bool = False) -> tuple[pricing.Totals, dict[str, Any], dict[str, Any]]:
    if not cart or not carts.entries(cart):
        raise ApiError(409, "cart_empty", "Your cart is empty.")
    for v, _, config in carts.entries(cart):
        carts.sellable(db, v.id)
        if v.product.kind == "kit":
            pricing.validate_kit_config(v.product, config)
    shipping.check_pin_state(pincode, state_code)
    lines = pricing.build_lines(db, carts.entries(cart))
    value = sum((ln.gross for ln in lines), Decimal(0))
    minimum = Decimal(str(store_settings.get(db, "checkout")["min_order"]))
    if value < minimum:
        raise ApiError(422, "min_order", f"The minimum order value is ₹{minimum:,.0f}.")
    opts = shipping.options(db, carts.products(db, lines), pincode, state_code, value)
    if not opts["serviceable"]:
        raise ApiError(422, "not_serviceable", opts["message"], {"field": "pincode"})
    chosen = next((m for m in opts["methods"] if m["code"] == method), None) or opts["methods"][0]
    cod_ok = opts["cod_available"] and chosen["cod"]
    if payment_method == "cod" and not cod_ok:
        if lock:
            raise ApiError(422, "cod_unavailable", "Cash on delivery is not available for this order.")
        payment_method = "razorpay"
    totals = pricing.compute(db, lines, user=user, email=email, coupon_code=cart.coupon_code, state_code=state_code, shipping_quote=chosen["price"],
                             payment_method=payment_method, redeem_points=points, lock_coupon=lock)
    return totals, chosen, {**opts, "payment_methods": payment_methods(db, cod_ok), "selected": chosen["code"], "payment_method": payment_method}


def place(db: Session, cart: Cart, user: User | None, data: dict[str, Any], key: str) -> tuple[Order, str | None]:
    """Returns the order and, the first time only, the guest access token."""
    scoped = sha256(f"{user.id if user else cart.id}:{key}")
    if existing := db.scalar(select(Order).where(Order.idempotency_key == scoped)):
        return existing, None
    cfg = store_settings.get(db, "checkout")
    if not user and not cfg["guest_checkout"]:
        raise ApiError(401, "sign_in_required", "Please sign in to check out.")
    if data["payment_method"] == "razorpay" and not razorpay_gateway.enabled():
        raise ApiError(503, "payments_unavailable", "Online payment is not set up yet. Please choose another method.")
    ship, bill = data["shipping_address"], data["billing_address"]
    if user:  # serialise this customer's checkouts so points and first-order coupons cannot be spent twice
        db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    db.scalar(select(Cart.id).where(Cart.id == cart.id).with_for_update())
    totals, chosen, _ = quote(db, cart, user, pincode=ship["pincode"], state_code=ship["state_code"], email=data["email"], method=data.get("shipping_method"),
                              payment_method=data["payment_method"], points=data.get("points", 0), lock=True)
    expected = data.get("expected_total")
    if expected is not None and Decimal(str(expected)) != totals.grand_total:
        raise ApiError(409, "total_changed", "Prices, stock or shipping changed while you were checking out. Please review the new total.",
                       pricing.totals_json(totals))
    order, token = build(db, totals, user=user, email=data["email"], phone=ship["phone"], name=ship["name"], ship=ship, bill=bill, gstin=data.get("gstin", ""),
                         company=data.get("company_name", ""), payment_method=data["payment_method"], method=chosen, note=data.get("note", ""), key=scoped)
    order.shipping_meta = {**order.shipping_meta, "cart_id": cart.id}  # emptied when the order is confirmed
    if totals.coupon:
        totals.coupon.used_count += 1
        db.add(CouponRedemption(coupon_id=totals.coupon.id, order_id=order.id, email=order.email.lower()))
    if totals.points and user:
        orders.add_points(db, user.id, -totals.points, f"Redeemed on order {order.number}", f"redeem:{order.id}", order.id)
    if order.payment_method == "cod":
        orders.confirm(db, order, "Cash on delivery order placed")
    elif totals.grand_total == 0:
        orders.set_payment_status(db, order, "paid", "Nothing to pay")
        orders.confirm(db, order, "Nothing to pay")
    if user and data.get("save_address"):
        db.add(Address(user_id=user.id, **{k: ship[k] for k in ("name", "phone", "line1", "line2", "city", "state_code", "pincode")}))
    try:
        db.commit()
    except IntegrityError:  # the same key raced in from a double tap
        db.rollback()
        if existing := db.scalar(select(Order).where(Order.idempotency_key == scoped)):
            return existing, None
        raise
    return order, token


def build(db: Session, totals: pricing.Totals, *, user: User | None, email: str, phone: str, name: str, ship: dict, bill: dict, gstin: str, company: str,
          payment_method: str, method: dict[str, Any], note: str = "", key: str | None = None, hold_minutes: int | None = None) -> tuple[Order, str]:
    token = new_token()
    order = Order(number=orders.new_number("BB"), user_id=user.id if user else None, idempotency_key=key, access_token_hash=sha256(token), status="pending_payment",
                  payment_method=payment_method, email=email.lower(), phone=phone, customer_name=name, company_name=company, gstin=gstin, shipping_address=ship,
                  billing_address=bill, shipping_method=method["name"][:40], shipping_meta=_plain(method), items_total=totals.items_total,
                  coupon_code=totals.coupon.code if totals.coupon else "", coupon_discount=totals.coupon_discount, points_redeemed=totals.points,
                  points_discount=totals.points_discount, shipping_total=totals.shipping, cod_fee=totals.cod_fee, tax_total=totals.tax, grand_total=totals.grand_total,
                  tax_breakup=totals.breakup, customer_note=note)
    for ln in totals.lines:
        p = ln.variant.product
        order.items.append(OrderItem(variant_id=ln.variant.id, product_id=p.id, kit_name=ln.kit_name, name=ln.variant.label, sku=ln.variant.sku, hsn_code=p.hsn_code,
                                     qty=ln.qty, list_price=ln.list_price, unit_price=ln.unit_price, discount=ln.discount, gst_rate=p.tax_class.rate,
                                     taxable_value=ln.taxable, tax_amount=ln.tax, line_total=ln.total, unit_cost=ln.variant.cost_price))
    db.add(order)
    db.flush()
    orders.add_history(db, order, "pending_payment", "Order created", frm="")
    inventory.reserve(db, order, hold_minutes or int(store_settings.get(db, "checkout")["reservation_minutes"]))
    return order, token


def _plain(d: dict[str, Any]) -> dict[str, Any]:
    return {k: str(v) if isinstance(v, Decimal) else v for k, v in d.items()}
