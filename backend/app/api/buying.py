"""Cart, checkout, payments, orders and webhooks."""
import json
from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Header, Query, Request, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from ..config import config
from ..errors import ApiError, not_found
from ..integrations import storage
from ..integrations.shipping import parse_activity
from ..models import (
    Cart,
    CartItem,
    CreditNote,
    Invoice,
    LoyaltyTransaction,
    Order,
    Payment,
    Product,
    Quotation,
    QuotationItem,
    Refund,
    ReturnRequest,
    Shipment,
    SupportTicket,
    TicketMessage,
    utcnow,
)
from ..security.core import human, limiter, new_token, rate_limit, same, sha256
from ..services import carts, checkout, invoicing, notify, orders, payments, pricing, privacy, shipping, store_settings
from .deps import CurrentUser, Db, MaybeUser, Page, paginate
from .schemas import (
    CartAdd,
    CartBulk,
    CartUpdate,
    CheckoutIn,
    CouponIn,
    MessageIn,
    QuotationIn,
    QuoteAccept,
    QuoteIn,
    ReasonIn,
    ReturnIn,
    TicketIn,
    VerifyIn,
)

router = APIRouter()


# --- cart ----------------------------------------------------------------------------------------------------------
@router.get("/cart", tags=["cart"])
def get_cart(request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    return carts.view(db, carts.find(db, request, user), user)


def _config(item: CartAdd) -> list[dict] | None:
    return [p.model_dump() for p in item.kit_config] if item.kit_config is not None else None


@router.post("/cart/items", tags=["cart"], dependencies=[Depends(rate_limit("cart", 120, 60))])
def add_item(body: CartAdd, request: Request, response: Response, user: MaybeUser, db: Db) -> dict[str, Any]:
    cart = carts.ensure(db, request, response, user)
    carts.add(db, cart, body.variant_id, body.qty, _config(body))
    db.commit()
    return carts.view(db, cart, user)


@router.post("/cart/bulk", tags=["cart"], dependencies=[Depends(rate_limit("cart-bulk", 20, 60))])
def add_many(body: CartBulk, request: Request, response: Response, user: MaybeUser, db: Db) -> dict[str, Any]:
    """Adds what it can and reports the rest, for projects and BOM uploads."""
    cart = carts.ensure(db, request, response, user)
    skipped = []
    for item in body.items:
        try:
            with db.begin_nested():
                carts.add(db, cart, item.variant_id, item.qty, _config(item))
        except ApiError as e:
            skipped.append({"variant_id": item.variant_id, "message": e.message})
    db.commit()
    db.refresh(cart)
    return {"cart": carts.view(db, cart, user), "skipped": skipped, "added": len(body.items) - len(skipped)}


def _item(db: Any, request: Request, user: Any, item_id: int) -> tuple[Cart, CartItem]:
    cart = carts.find(db, request, user)
    item = next((i for i in cart.items if i.id == item_id), None) if cart else None
    if not item:
        raise not_found("That cart item")
    return cart, item


@router.patch("/cart/items/{item_id}", tags=["cart"], dependencies=[Depends(rate_limit("cart-edit", 120, 60))])
def update_item(item_id: int, body: CartUpdate, request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    cart, item = _item(db, request, user, item_id)
    if body.qty is not None:
        if not item.variant.min_qty <= body.qty <= item.variant.max_qty:
            raise ApiError(422, "bad_qty", f"Choose between {item.variant.min_qty} and {item.variant.max_qty}.")
        item.qty = body.qty
    if body.saved_for_later is not None:
        twin = next((i for i in cart.items if i.id != item.id and i.variant_id == item.variant_id and i.kit_config == item.kit_config and i.saved_for_later == body.saved_for_later), None)
        if twin:
            twin.qty = min(twin.qty + item.qty, item.variant.max_qty)
            cart.items.remove(item)
        else:
            item.saved_for_later = body.saved_for_later
    db.commit()
    return carts.view(db, cart, user)


@router.delete("/cart/items/{item_id}", tags=["cart"])
def remove_item(item_id: int, request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    cart, item = _item(db, request, user, item_id)
    cart.items.remove(item)
    db.commit()
    return carts.view(db, cart, user)


@router.put("/cart/coupon", tags=["cart"], dependencies=[Depends(rate_limit("coupon", 30, 600))])
def set_coupon(body: CouponIn, request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    cart = carts.find(db, request, user)
    if not cart or not carts.entries(cart):
        raise ApiError(409, "cart_empty", "Add something to your cart first.")
    c, _, _ = pricing.check_coupon(db, body.code, pricing.build_lines(db, carts.entries(cart)), user, None)
    cart.coupon_code = c.code
    db.commit()
    return carts.view(db, cart, user)


@router.delete("/cart/coupon", tags=["cart"])
def drop_coupon(request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    if cart := carts.find(db, request, user):
        cart.coupon_code = None
        db.commit()
    return carts.view(db, cart, user)


# --- checkout ------------------------------------------------------------------------------------------------------
@router.post("/checkout/quote", tags=["checkout"], dependencies=[Depends(rate_limit("quote", 90, 300))])
def quote(body: QuoteIn, request: Request, user: MaybeUser, db: Db) -> dict[str, Any]:
    totals, _, opts = checkout.quote(db, carts.find(db, request, user), user, pincode=body.pincode, state_code=body.state_code, email=body.email, method=body.shipping_method,
                                     payment_method=body.payment_method, points=body.points)
    return {"totals": pricing.totals_json(totals), "shipping": opts}


@router.post("/checkout", tags=["checkout"], status_code=201, dependencies=[Depends(rate_limit("checkout", 20, 600))])
def place_order(body: CheckoutIn, request: Request, user: MaybeUser, db: Db, idempotency_key: Annotated[str, Header(min_length=8, max_length=80)]) -> dict[str, Any]:
    cart = carts.find(db, request, user)
    if not cart:
        raise ApiError(409, "cart_empty", "Your cart is empty.")
    data = body.model_dump()
    if not body.accept_terms:
        raise ApiError(422, "terms_needed", "Please accept the terms before you order.", {"field": "accept_terms"})
    data["billing_address"] = data["billing_address"] or data["shipping_address"]
    if body.gstin and body.gstin[:2] != data["billing_address"]["state_code"]:
        raise ApiError(422, "gstin_state", "The GSTIN belongs to a different state from the billing address.", {"field": "gstin"})
    order, token = checkout.place(db, cart, user, data, idempotency_key)
    if token is not None:
        privacy.consent(db, request, "checkout", order.email, user.id if user else None, terms=True, privacy=True, adult=True)
        db.commit()
    if token is None:  # a repeat of the same request: only the shopper who made it holds this cart and key
        token = new_token()
        order.access_token_hash = sha256(token)
        db.commit()
    out: dict[str, Any] = {"order_number": order.number, "access_token": token, "status": order.status, "payment": None}
    if order.payment_method == "razorpay" and order.status == "pending_payment":
        out["payment"] = payments.start(db, order)
    return out


def find_order(db: Any, number: str, user: Any, token: str) -> Order:
    """Owner by session, or guest by the token issued at checkout. Anything else looks like a missing order."""
    order = db.scalar(select(Order).where(Order.number == number.strip().upper()[:30]))
    if order and ((user and order.user_id == user.id) or (token and same(sha256(token), order.access_token_hash))):
        return order
    if token:
        limiter.hit(f"order-token:{number.strip().upper()[:30]}", 30, 600)  # nobody can guess at a token for long
    raise not_found("That order")


Token = Annotated[str, Header(alias="X-Order-Token", max_length=100)]


@router.post("/payments/{number}/start", tags=["payments"], dependencies=[Depends(rate_limit("pay", 20, 600))])
def retry_payment(number: str, user: MaybeUser, db: Db, token: Token = "") -> dict[str, Any]:
    return payments.start(db, find_order(db, number, user, token))


@router.post("/payments/{number}/verify", tags=["payments"], dependencies=[Depends(rate_limit("verify-pay", 30, 600))])
def verify_payment(number: str, body: VerifyIn, user: MaybeUser, db: Db, token: Token = "") -> dict[str, Any]:
    order = find_order(db, number, user, token)
    state = payments.verify(db, order, body.razorpay_payment_id, body.razorpay_signature)
    db.refresh(order)
    return {"payment": state, "status": order.status, "payment_status": order.payment_status}


# --- webhooks ------------------------------------------------------------------------------------------------------
@router.post("/webhooks/razorpay", tags=["webhooks"])
async def razorpay_webhook(request: Request) -> dict[str, str]:
    from starlette.concurrency import run_in_threadpool

    from ..db import SessionLocal
    raw = await request.body()
    signature = request.headers.get("x-razorpay-signature", "")

    def work() -> str:
        from ..integrations.razorpay_gateway import webhook_signature_ok
        if not webhook_signature_ok(raw, signature):  # before parsing anything
            raise ApiError(400, "bad_signature", "Invalid signature.")
        try:
            body = json.loads(raw)
        except ValueError as e:
            raise ApiError(400, "bad_json", "Invalid body.") from e
        # The event id header is what Razorpay documents for duplicates. A body hash covers its absence.
        event_id = request.headers.get("x-razorpay-event-id") or "sha256:" + sha256(raw.decode("utf-8", "replace"))
        with SessionLocal() as db:
            return payments.handle_webhook(db, raw, body, signature, event_id)
    return {"result": await run_in_threadpool(work)}


@router.post("/webhooks/shipping", tags=["webhooks"])
async def shipping_webhook(request: Request) -> dict[str, str]:
    """Shiprocket posts here with our token in x-api-key. Its docs ask that the URL not contain the word shiprocket."""
    from starlette.concurrency import run_in_threadpool

    from ..db import SessionLocal
    if not config.shiprocket_webhook_token or not same(request.headers.get("x-api-key", ""), config.shiprocket_webhook_token):
        raise ApiError(401, "bad_token", "Invalid token.")
    try:
        body = json.loads(await request.body())
    except ValueError as e:
        raise ApiError(400, "bad_json", "Invalid body.") from e

    def work() -> str:
        with SessionLocal() as db:
            awb = str(body.get("awb") or "")
            row = db.scalar(select(Shipment).where(Shipment.awb == awb, Shipment.provider == "shiprocket")) if awb else None
            if not row:
                return "ignored"
            points = [p for s in body.get("scans") or [] if isinstance(s, dict) and (p := parse_activity(s))]
            return shipping.apply_tracking(db, row.id, str(body.get("current_status") or ""), points, "webhook")
    return {"result": await run_in_threadpool(work)}


# --- orders --------------------------------------------------------------------------------------------------------
STEPS = ("confirmed", "packed", "shipped", "out_for_delivery", "delivered")


def looks(db: Any, *rows: Order) -> dict[int, dict[str, Any]]:
    """Slug and picture of each product in these orders. A product that was deleted since is left out."""
    ids = {i.product_id for o in rows for i in o.items if i.product_id}
    found = db.scalars(select(Product).where(Product.id.in_(ids)).options(selectinload(Product.images), joinedload(Product.category))).unique() if ids else ()
    return {p.id: {"slug": p.slug, "image": p.images[0].url if p.images else None, "art": p.art or p.category.art} for p in found}


NO_LOOK: dict[str, Any] = {"slug": None, "image": None, "art": ""}


def order_json(db: Any, o: Order, full: bool = True, seen: dict[int, dict[str, Any]] | None = None) -> dict[str, Any]:
    seen = looks(db, o) if seen is None else seen
    out: dict[str, Any] = {"number": o.number, "status": o.status, "status_label": orders.LABELS[o.status], "payment_status": o.payment_status, "payment_method": o.payment_method,
                           "grand_total": o.grand_total, "created_at": o.created_at, "item_count": sum(i.qty for i in o.items),
                           "preview": [{"name": i.name, "qty": i.qty, **seen.get(i.product_id or 0, NO_LOOK)} for i in o.items[:4]]}
    if not full:
        return out
    invoice = db.scalar(select(Invoice).where(Invoice.order_id == o.id))
    window = int(store_settings.get(db, "shipping")["return_window_days"])
    pending = db.scalar(select(ReturnRequest.id).where(ReturnRequest.order_id == o.id, ReturnRequest.kind == "cancel", ReturnRequest.status == "requested"))
    return {**out, "customer_name": o.customer_name, "email": o.email, "phone": o.phone, "company_name": o.company_name, "gstin": o.gstin, "shipping_address": o.shipping_address,
            "billing_address": o.billing_address, "shipping_method": o.shipping_method, "eta_text": o.shipping_meta.get("eta_text", ""), "items_total": o.items_total, "coupon_code": o.coupon_code, "coupon_discount": o.coupon_discount,
            "points_discount": o.points_discount, "shipping_total": o.shipping_total, "cod_fee": o.cod_fee, "tax_total": o.tax_total, "tax_breakup": o.tax_breakup, "delivered_at": o.delivered_at,
            "items": [{"id": i.id, "name": i.name, "sku": i.sku, **seen.get(i.product_id or 0, NO_LOOK), "kit_name": i.kit_name, "qty": i.qty, "returnable_qty": i.qty - i.returned_qty, "unit_price": i.unit_price,
                       "line_total": i.line_total, "gst_rate": i.gst_rate} for i in o.items],
            "timeline": [{"kind": h.kind, "status": h.to_status, "label": orders.LABELS.get(h.to_status, h.to_status.replace("_", " ").capitalize()), "note": h.note if h.actor in ("courier", "customer") else "", "at": h.created_at}
                         for h in o.history if h.kind == "order"],
            "shipments": [{"direction": s.direction, "courier": s.courier, "awb": s.awb, "tracking_url": s.tracking_url, "status": s.status, "events": [
                {"status": e.status, "location": e.location, "description": e.description, "at": e.occurred_at} for e in s.events]} for s in o.shipments if s.status != "cancelled"],
            "invoice": {"number": invoice.number, "date": invoice.invoice_date} if invoice else None,
            "refunds": [{"amount": r.amount, "status": r.status, "at": r.created_at} for r in db.scalars(select(Refund).where(Refund.order_id == o.id, Refund.status != "failed"))],
            "returns": [{"number": r.number, "kind": r.kind, "status": r.status, "reason": r.reason, "note": r.staff_note, "at": r.created_at} for r in db.scalars(select(ReturnRequest).where(ReturnRequest.order_id == o.id))],
            "can_pay": o.payment_method == "razorpay" and o.status in ("pending_payment", "payment_failed"), "can_cancel": o.status in orders.UNSHIPPED - {"packed", "ready"} and not pending, "cancel_pending": bool(pending),
            "can_return": o.status == "delivered" and bool(o.delivered_at) and utcnow() < o.delivered_at + timedelta(days=window) and any(i.qty > i.returned_qty for i in o.items)}


@router.get("/orders", tags=["orders"])
def my_orders(user: CurrentUser, db: Db, page: Page = 1, returns: bool = False) -> dict[str, Any]:
    stmt = select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())
    if returns:
        stmt = stmt.where(select(ReturnRequest.id).where(ReturnRequest.order_id == Order.id).exists() | select(Refund.id).where(Refund.order_id == Order.id).exists())
    return paginate(db, stmt, page, 10, lambda o: order_json(db, o, False))


@router.get("/orders/{number}", tags=["orders"], dependencies=[Depends(rate_limit("order", 120, 600))])
def get_order(number: str, user: MaybeUser, db: Db, token: Token = "") -> dict[str, Any]:
    return order_json(db, find_order(db, number, user, token))


@router.post("/orders/track", tags=["orders"], dependencies=[Depends(rate_limit("track", 15, 600))])
def track(body: dict[str, str], db: Db) -> dict[str, Any]:
    """Guest tracking by order number and email. Shows progress only, never the address or the bill."""
    number, email = str(body.get("number", "")).strip().upper()[:30], str(body.get("email", "")).strip().lower()
    o = db.scalar(select(Order).where(Order.number == number, func.lower(Order.email) == email))
    if not o:
        raise ApiError(404, "not_found", "No order matches that number and email.")
    full = order_json(db, o)
    return {k: full[k] for k in ("number", "status", "status_label", "created_at", "timeline", "shipments", "eta_text", "item_count")}


@router.post("/orders/{number}/cancel", tags=["orders"], dependencies=[Depends(rate_limit("cancel", 10, 600))])
def cancel_order(number: str, body: ReasonIn, user: MaybeUser, db: Db, token: Token = "") -> dict[str, Any]:
    order = orders.lock(db, find_order(db, number, user, token).id)
    if order.status in ("pending_payment", "payment_failed") or (order.payment_method == "cod" and order.status == "confirmed" and not order.shipments):
        orders.cancel(db, order, f"Cancelled by customer: {body.reason}", "customer")
        db.commit()
        return order_json(db, order)
    if order.status not in orders.UNSHIPPED - {"packed", "ready"}:
        raise ApiError(409, "too_late", "This order is already packed or shipped. Contact support or return it after delivery.")
    if db.scalar(select(ReturnRequest.id).where(ReturnRequest.order_id == order.id, ReturnRequest.kind == "cancel", ReturnRequest.status == "requested")):
        raise ApiError(409, "already_requested", "You have already asked to cancel this order.")
    ask = ReturnRequest(number=orders.new_number("CAN"), order_id=order.id, kind="cancel", reason=body.reason)
    db.add(ask)
    db.flush()
    notify.staff(db, f"cancel:{ask.id}", f"Cancellation request for {order.number}", f"{order.customer_name} asks to cancel. Reason: {body.reason}\n\nThe order is not packed yet. Approve or decline it before you pack.", "/admin/returns")
    orders.add_history(db, order, order.status, f"Cancellation requested: {body.reason}", "customer")
    db.commit()
    return order_json(db, order)


@router.post("/orders/{number}/return", tags=["returns"], status_code=201, dependencies=[Depends(rate_limit("return", 10, 600))])
def return_order(number: str, body: ReturnIn, user: MaybeUser, db: Db, token: Token = "") -> dict[str, Any]:
    order = find_order(db, number, user, token)
    shipping.request_return(db, order, [(i.order_item_id, i.qty) for i in body.items], body.reason)
    db.refresh(order)
    return order_json(db, order)


def pdf(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name.replace("/", "-")}.pdf"', "Cache-Control": "private, no-store"})


@router.get("/orders/{number}/invoice", tags=["invoices"], dependencies=[Depends(rate_limit("invoice", 60, 600))])
def order_invoice(number: str, user: MaybeUser, db: Db, token: Token = "") -> Response:
    order = find_order(db, number, user, token)
    inv = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
    if not inv:
        raise ApiError(404, "no_invoice", "The invoice is created once the order is confirmed.")
    return pdf(invoicing.invoice_pdf(inv), inv.number)


@router.get("/invoices", tags=["invoices"])
def my_invoices(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    rows = db.execute(select(Invoice, Order.number).join(Order).where(Order.user_id == user.id).order_by(Invoice.id.desc()).limit(200)).all()
    notes = db.execute(select(CreditNote, Order.number).join(Invoice, Invoice.id == CreditNote.invoice_id).join(Order, Order.id == Invoice.order_id).where(Order.user_id == user.id)).all()
    return [{"kind": "invoice", "id": i.id, "number": i.number, "date": i.invoice_date, "total": i.total, "order": n} for i, n in rows] + [
        {"kind": "credit_note", "id": c.id, "number": c.number, "date": c.note_date, "total": c.total, "order": n} for c, n in notes]


@router.get("/credit-notes/{note_id}", tags=["invoices"], dependencies=[Depends(rate_limit("invoice", 60, 600))])
def my_credit_note(note_id: int, user: CurrentUser, db: Db) -> Response:
    note = db.scalar(select(CreditNote).join(Invoice).join(Order).where(CreditNote.id == note_id, Order.user_id == user.id))
    if not note:
        raise not_found("That credit note")
    return pdf(invoicing.credit_note_pdf(note), note.number)


@router.get("/loyalty", tags=["account"])
def loyalty(user: CurrentUser, db: Db) -> dict[str, Any]:
    rows = db.scalars(select(LoyaltyTransaction).where(LoyaltyTransaction.user_id == user.id).order_by(LoyaltyTransaction.id.desc()).limit(100))
    return {"balance": pricing.points_balance(db, user.id), "referral_code": user.referral_code, "settings": store_settings.get(db, "loyalty"),
            "history": [{"points": r.points, "reason": r.reason, "at": r.created_at} for r in rows]}


# --- support -------------------------------------------------------------------------------------------------------
def ticket_json(t: SupportTicket, staff: bool = False) -> dict[str, Any]:
    return {"id": t.id, "number": t.number, "subject": t.subject, "category": t.category, "status": t.status, "name": t.name, "email": t.email, "created_at": t.created_at, "updated_at": t.updated_at,
            "answer_by": t.answer_by, "solve_by": t.solve_by, "answered_at": t.answered_at,
            "messages": [{"from_staff": m.from_staff, "internal": m.internal, "body": m.body, "at": m.created_at} for m in t.messages if staff or not m.internal]}


@router.post("/support/tickets", tags=["support"], status_code=201, dependencies=[Depends(rate_limit("ticket", 6, 3600)), Depends(human)])
def open_ticket(body: TicketIn, user: MaybeUser, db: Db) -> dict[str, Any]:
    order = db.scalar(select(Order).where(Order.number == body.order_number.upper(), func.lower(Order.email) == body.email.lower())) if body.order_number else None
    t = SupportTicket(number=orders.new_number("TKT"), user_id=user.id if user else None, name=body.name, email=user.email if user else body.email, subject=body.subject, category=body.category,
                      order_id=order.id if order else None, answer_by=utcnow() + timedelta(hours=48), solve_by=utcnow() + timedelta(days=30) if body.category in ("grievance", "privacy") else None, messages=[TicketMessage(body=body.message, author_id=user.id if user else None)])
    db.add(t)
    db.flush()
    notify.queue(db, key=f"ticket:{t.id}", channel="email", template="ticket_opened", recipient=t.email, user_id=t.user_id, subject=f"We received your message ({t.number})",
                 body={"grievance": f"Your complaint number is {t.number}. The grievance officer will reply within 48 hours and resolve it within one month.",
                       "privacy": f"Your request number is {t.number}. We will check that the request comes from you, and complete it within 30 days."}.get(
                           body.category, f"Our team will reply by email. Your ticket number is {t.number}."))
    kind = {"grievance": "Complaint", "privacy": "Privacy request"}.get(body.category, "Message")
    notify.staff(db, f"ticket:{t.id}", f"{kind} {t.number}: {t.subject}", f"From {t.name}, {t.email}\n\n{body.message[:1500]}", "/admin/tickets")
    db.commit()
    return {"number": t.number}


@router.get("/support/tickets", tags=["support"])
def my_tickets(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    return [ticket_json(t) for t in db.scalars(select(SupportTicket).where(SupportTicket.user_id == user.id).order_by(SupportTicket.id.desc()).limit(100))]


@router.post("/support/tickets/{ticket_id}/reply", tags=["support"], dependencies=[Depends(rate_limit("ticket-reply", 30, 3600))])
def reply_ticket(ticket_id: int, body: MessageIn, user: CurrentUser, db: Db) -> dict[str, Any]:
    t = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id, SupportTicket.user_id == user.id))
    if not t:
        raise not_found("That ticket")
    t.messages.append(TicketMessage(body=body.message, author_id=user.id))
    t.status, t.updated_at = "open", utcnow()
    db.flush()
    notify.staff(db, f"ticket-more:{t.messages[-1].id}", f"New reply on {t.number}: {t.subject}", body.message[:1500], "/admin/tickets")
    db.commit()
    return ticket_json(t)


# --- quotations ----------------------------------------------------------------------------------------------------
def quotation_json(q: Quotation, staff: bool = False) -> dict[str, Any]:
    priced = q.status not in ("requested",) or staff
    goods = sum((i.unit_price or 0) * i.qty for i in q.items)
    return {"id": q.id, "number": q.number, "kind": q.kind, "status": q.status, "name": q.name, "organisation": q.organisation, "organisation_type": q.organisation_type, "email": q.email, "phone": q.phone, "gstin": q.gstin,
            "requirement": q.requirement, "valid_until": q.valid_until, "terms": q.terms, "created_at": q.created_at, "has_po": bool(q.po_file), "shipping_charge": q.shipping_charge, "order_id": q.order_id,
            "items": [{"variant_id": i.variant_id, "name": i.variant.label, "sku": i.variant.sku, "slug": i.variant.product.slug, "qty": i.qty, "list_price": i.variant.price, "unit_price": i.unit_price if priced else None} for i in q.items],
            "total": goods + q.shipping_charge if priced and q.items and all(i.unit_price is not None for i in q.items) else None}


@router.post("/quotations", tags=["quotations"], status_code=201, dependencies=[Depends(rate_limit("quotation", 8, 3600)), Depends(human)])
def request_quotation(body: QuotationIn, user: MaybeUser, db: Db) -> dict[str, str]:
    if not body.items and len(body.requirement.strip()) < 10:
        raise ApiError(422, "empty_request", "Add products or describe what you need.", {"field": "requirement"})
    token = new_token()
    q = Quotation(number=orders.new_number("QT"), user_id=user.id if user else None, access_token_hash=sha256(token), **body.model_dump(exclude={"items"}))
    for i in body.items:
        carts.sellable(db, i.variant_id)
        q.items.append(QuotationItem(variant_id=i.variant_id, qty=i.qty))
    db.add(q)
    db.flush()
    notify.queue(db, key=f"quote:{q.id}", channel="email", template="quote_received", recipient=q.email, user_id=q.user_id, subject=f"We received your request ({q.number})",
                 body="Our team will send a quotation with prices and validity.", link=f"{config.site_url}/quotations/{q.number}?token={token}")
    notify.staff(db, f"quote:{q.id}", f"Quotation request {q.number}", f"From {q.name}{f' at {q.organisation}' if q.organisation else ''}, {len(q.items)} products.\n\n{q.requirement[:1500]}", "/admin/quotations")
    db.commit()
    return {"number": q.number, "token": token}


def find_quotation(db: Any, number: str, user: Any, token: str) -> Quotation:
    q = db.scalar(select(Quotation).where(Quotation.number == number.upper()))
    if q and ((user and q.user_id == user.id) or (token and same(sha256(token), q.access_token_hash))):
        return q
    raise not_found("That quotation")


@router.get("/quotations", tags=["quotations"])
def my_quotations(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    return [quotation_json(q) for q in db.scalars(select(Quotation).where(Quotation.user_id == user.id).order_by(Quotation.id.desc()).limit(100))]


@router.get("/quotations/{number}", tags=["quotations"])
def get_quotation(number: str, user: MaybeUser, db: Db, token: Annotated[str, Query(max_length=100)] = "") -> dict[str, Any]:
    return quotation_json(find_quotation(db, number, user, token))


@router.get("/quotations/{number}/pdf", tags=["quotations"], dependencies=[Depends(rate_limit("invoice", 60, 600))])
def quotation_pdf(number: str, user: MaybeUser, db: Db, token: Annotated[str, Query(max_length=100)] = "") -> Response:
    q = find_quotation(db, number, user, token)
    if q.status == "requested":
        raise ApiError(409, "not_ready", "This quotation is still being prepared.")
    return pdf(quotation_document(db, q), q.number)


@router.post("/quotations/{number}/purchase-order", tags=["quotations"], dependencies=[Depends(rate_limit("quote-po", 10, 3600))])
def upload_purchase_order(number: str, user: MaybeUser, db: Db, file: Annotated[UploadFile, File()], token: Annotated[str, Query(max_length=100)] = "") -> dict[str, bool]:
    q = find_quotation(db, number, user, token)
    if q.status not in ("sent", "accepted"):
        raise ApiError(409, "not_ready", "Wait for our quotation, then attach your purchase order.")
    q.po_file = storage.save_pdf(file.file.read(8 * 1024 * 1024 + 1), "purchase-orders", private=True)
    db.commit()
    return {"has_po": True}


def quotation_document(db: Any, q: Quotation) -> bytes:
    from ..india import inr, pct
    rows = [[f"{i.variant.label}\n{i.variant.sku}", i.variant.product.hsn_code or "-", str(i.qty), inr(i.unit_price or 0, ""), pct(i.variant.product.tax_class.rate), inr((i.unit_price or 0) * i.qty, "")] for i in q.items]
    total = sum((i.unit_price or 0) * i.qty for i in q.items) + q.shipping_charge
    if q.shipping_charge:
        rows.append(["Shipping", "", "1", inr(q.shipping_charge, ""), "", inr(q.shipping_charge, "")])
    return invoicing.simple_pdf(db, f"Quotation {q.number}", [("Prepared for", f"{q.name}{', ' + q.organisation if q.organisation else ''}"), ("GSTIN", q.gstin or "Not given"),
                                ("Valid until", f"{q.valid_until:%d %b %Y}" if q.valid_until else "Not set")], ["Item", "HSN", "Qty", "Unit price", "GST %", "Amount"], [78, 20, 14, 25, 16, 27], rows, 2,
                                ["All prices are in rupees and include GST.", q.terms], ("Total", inr(total)))


@router.post("/quotations/{number}/accept", tags=["quotations"], dependencies=[Depends(rate_limit("quote-accept", 10, 600))])
def accept_quotation(number: str, body: QuoteAccept, request: Request, user: MaybeUser, db: Db, token: Annotated[str, Query(max_length=100)] = "") -> dict[str, Any]:
    from ..services import quoting
    if not body.accept_terms:
        raise ApiError(422, "terms_needed", "Please accept the terms before you order.", {"field": "accept_terms"})
    q = find_quotation(db, number, user, token)
    privacy.consent(db, request, "quotation", q.email, user.id if user else None, terms=True, privacy=True)
    order, access = quoting.convert(db, q.id, body.shipping_address.model_dump(), (body.billing_address or body.shipping_address).model_dump(), body.payment_method)
    out: dict[str, Any] = {"order_number": order.number, "access_token": access, "status": order.status, "payment": None}
    if order.payment_method == "razorpay":
        out["payment"] = payments.start(db, order)
    return out


def latest_payment(db: Any, order_id: int) -> Payment | None:
    return db.scalar(select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc()))
