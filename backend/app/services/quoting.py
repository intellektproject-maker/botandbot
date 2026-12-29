"""Approved quotation -> order, at the quoted prices."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..integrations import razorpay_gateway
from ..models import Order, Quotation, User, utcnow
from . import checkout, pricing, shipping
from .invoicing import IST


def convert(db: Session, quotation_id: int, ship: dict, bill: dict, method: str) -> tuple[Order, str]:
    q = db.scalar(select(Quotation).where(Quotation.id == quotation_id).with_for_update(of=Quotation).execution_options(populate_existing=True))
    if q.status != "sent":
        raise ApiError(409, "not_open", "This quotation is not open for approval.")
    if q.valid_until and q.valid_until < utcnow().astimezone(IST).date():
        raise ApiError(409, "expired", "This quotation has expired. Ask us for an updated one.")
    if not q.items or any(i.unit_price is None for i in q.items):
        raise ApiError(409, "incomplete", "This quotation has no final prices yet.")
    if method == "razorpay" and not razorpay_gateway.enabled():
        raise ApiError(503, "payments_unavailable", "Online payment is not set up yet. Choose bank transfer.")
    shipping.check_pin_state(ship["pincode"], ship["state_code"])
    lines = []
    for i in q.items:
        if i.variant.product.kind == "kit":
            kit = pricing.build_lines(db, [(i.variant, i.qty, None)])
            target, base = i.unit_price * i.qty, sum((ln.gross for ln in kit), Decimal(0))
            for ln in kit:
                ln.unit_price = ln.unit_price * target / base if base else Decimal(0)
            kit[0].unit_price += (target - sum((ln.gross for ln in kit), Decimal(0))) / kit[0].qty
            lines += kit
        else:
            lines.append(pricing.Line(i.variant, i.qty, i.variant.price, i.unit_price))
    totals = pricing.compute(db, lines, state_code=ship["state_code"], shipping_quote=q.shipping_charge, free_shipping_eligible=False, payment_method=method)
    order, token = checkout.build(db, totals, user=db.get(User, q.user_id) if q.user_id else None, email=q.email, phone=q.phone, name=q.name, ship=ship, bill=bill, gstin=q.gstin,
                                  company=q.organisation, payment_method=method, method={"name": "As quoted", "code": "quoted"}, note=f"Quotation {q.number}",
                                  hold_minutes=60 * 24 * 7 if method == "offline" else 60)
    q.status, q.order_id = "accepted", order.id
    db.commit()
    return order, token
