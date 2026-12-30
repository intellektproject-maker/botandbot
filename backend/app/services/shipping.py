"""Rates, serviceability, shipments, tracking and restrictions, on top of the provider adapters."""
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..india import rupees
from ..integrations import shipping as carriers
from ..integrations.shipping import Parcel, Rate, ShippingError, TrackPoint
from ..models import (
    Order,
    OrderItem,
    Product,
    ProductVariant,
    ReturnRequest,
    Shipment,
    ShippingRestriction,
    ShippingRule,
    TrackingEvent,
    Warehouse,
    utcnow,
)
from . import inventory, notify, orders, store_settings

# First PIN digits by state (three for Puducherry, whose districts sit inside other states). Used only to catch a mismatched state, because the state decides CGST/SGST or IGST.
PIN_PREFIX = {
    "35": ["744"], "37": ["50", "51", "52", "53"], "12": ["79"], "18": ["78"], "10": ["80", "81", "82", "84", "85"], "04": ["14", "16"],
    "22": ["49"], "26": ["36", "39"], "07": ["11"], "30": ["40"], "24": ["36", "37", "38", "39"], "06": ["12", "13"], "02": ["17"],
    "01": ["18", "19"], "20": ["81", "82", "83"], "29": ["56", "57", "58", "59"], "32": ["67", "68", "69"], "38": ["19"], "31": ["68"],
    "23": ["45", "46", "47", "48"], "27": ["40", "41", "42", "43", "44"], "14": ["79"], "17": ["79"], "15": ["79"], "13": ["79"],
    "21": ["75", "76", "77"], "34": ["533", "605", "607", "609", "673"], "03": ["14", "15", "16"], "08": ["30", "31", "32", "33", "34"], "11": ["73"],
    "33": ["60", "61", "62", "63", "64"], "36": ["50"], "16": ["79"], "09": ["20", "21", "22", "23", "24", "25", "26", "27", "28"],
    "05": ["24", "26"], "19": ["70", "71", "72", "73", "74"],
}


def check_pin_state(pincode: str, state_code: str) -> None:
    if not any(pincode.startswith(p) for p in PIN_PREFIX.get(state_code, [])):
        raise ApiError(422, "pin_state_mismatch", "That PIN code is not in the state you chose. Please check both.",
                       {"field": "pincode"})


def states_for_pin(pincode: str) -> list[str]:
    return [s for s, prefixes in PIN_PREFIX.items() if any(pincode.startswith(p) for p in prefixes)]


def parcel_for(items: list[tuple[Product, int]]) -> Parcel:
    """Actual or volumetric weight, whichever is higher (L x W x H / 5000), plus packing."""
    actual = sum(p.ship_weight_g * q for p, q in items) + 50
    volume = sum((p.ship_length_cm * p.ship_width_cm * p.ship_height_cm * q for p, q in items), Decimal(0))
    length = max((p.ship_length_cm for p, _ in items), default=Decimal(10))
    width = max((p.ship_width_cm for p, _ in items), default=Decimal(10))
    height = max(Decimal(3), (volume / (length * width)).quantize(Decimal("0.1"))) if length and width else Decimal(5)
    return Parcel(int(actual), length, width, height)


def billable_g(p: Parcel) -> int:
    return max(p.weight_g, int(p.length_cm * p.width_cm * p.height_cm / 5))


def restrictions(db: Session, products: list[Product], pincode: str, state: str | None) -> tuple[list[str], bool]:
    """(blocking messages, cod blocked)"""
    classes = {p.shipping_class for p in products}
    blocks, no_cod = [], False
    for r in db.scalars(select(ShippingRestriction).where(ShippingRestriction.is_active, ShippingRestriction.shipping_class.in_(classes))):
        scoped = bool(r.state_codes or r.pincode_prefixes)
        states = {state} if state else set(states_for_pin(pincode))
        hit = bool(states & set(r.state_codes)) or any(pincode.startswith(str(x)) for x in r.pincode_prefixes)
        if not scoped or hit:
            if r.block_cod_only:
                no_cod = True
            else:
                blocks.append(r.message)
    return blocks, no_cod


def rule_rates(db: Session, pincode: str, state: str | None, parcel: Parcel) -> list[Rate]:
    weight = billable_g(parcel)
    states = {state} if state else set(states_for_pin(pincode))
    best: dict[str, ShippingRule] = {}
    for r in db.scalars(select(ShippingRule).where(ShippingRule.is_active).order_by(ShippingRule.priority.desc(), ShippingRule.id)):
        if r.min_weight_g <= weight <= r.max_weight_g and (not r.state_codes or states & set(r.state_codes)):
            best.setdefault(r.method, r)
    out = []
    for method, r in best.items():
        extra = max(0, -(-(weight - 500) // 500))
        eta = f"{r.est_days_min} to {r.est_days_max} working days" if r.est_days_min and r.est_days_max else ""
        out.append(Rate(method, r.name, rupees(r.base_rate + r.per_extra_500g * extra), r.cod_allowed, eta))
    return sorted(out, key=lambda x: x.price)


def options(db: Session, products: list[tuple[Product, int]], pincode: str, state: str | None, order_value: Decimal,
            live: bool = True) -> dict[str, Any]:
    """What checkout and the PIN checker show. Falls back to store rates if the carrier is down, and says so."""
    s, checkout = store_settings.get(db, "shipping"), store_settings.get(db, "checkout")
    parcel = parcel_for(products)
    blocks, no_cod = restrictions(db, [p for p, _ in products], pincode, state)
    base = {"pincode": pincode, "weight_g": billable_g(parcel), "notice": "", "cod_available": False, "methods": []}
    if blocks:
        return {**base, "serviceable": False, "message": blocks[0]}
    if billable_g(parcel) > int(s["max_parcel_weight_g"]):
        return {**base, "serviceable": False, "message": "This order is too heavy for standard shipping. Please request a quotation."}
    rates, notice = [], ""
    if live and s["provider"] == "shiprocket" and carriers.configured("shiprocket"):
        try:
            found = carriers.PROVIDERS["shiprocket"].rates(s["default_pickup_pincode"], pincode, parcel, False)
            if not found:
                return {**base, "serviceable": False, "message": "Our courier partners do not deliver to this PIN code yet."}
            found.sort(key=lambda r: r.price)
            rates = found[:4]
        except ShippingError:
            notice = "Live courier rates are unavailable right now, so standard store rates are shown."
    if not rates:
        rates = rule_rates(db, pincode, state, parcel)
    if not rates:
        return {**base, "serviceable": False, "message": "We do not deliver to this PIN code yet."}
    cod = (checkout["cod_enabled"] and not no_cod and order_value <= Decimal(str(checkout["cod_max_order"])) and any(r.cod for r in rates))
    return {**base, "serviceable": True, "message": "", "notice": notice, "cod_available": bool(cod), "methods": [
        {"code": r.code, "name": r.name, "price": r.price, "cod": r.cod and bool(cod), "eta_text": r.eta_text, "source": r.source} for r in rates]}


# --- shipments -----------------------------------------------------------------------------------------------------
STATUS_RULES = [  # first match wins
    (r"rto.*(deliver|acknow)", "rto_delivered"), (r"\brto\b|return to origin", "rto"), (r"undeliver|ndr|failed", "ndr"),
    (r"out for delivery", "out_for_delivery"), (r"\bdelivered\b", "delivered"), (r"cancel", "cancelled"), (r"lost|damaged|destroyed", "lost"),
    (r"^(shipped|picked up|dispatched)$", "shipped"),
    (r"in transit|reached|shipped|picked up|dispatched|connected", "in_transit"), (r"pickup|manifest|awb|new|ready", "created"),
]
RANK = {"created": 0, "shipped": 1, "in_transit": 2, "ndr": 3, "out_for_delivery": 3, "rto": 4, "delivered": 5, "rto_delivered": 5, "lost": 5, "cancelled": 5}


def normalise(status: str) -> str | None:
    s = status.lower().replace("_", " ")
    return next((code for pattern, code in STATUS_RULES if re.search(pattern, s)), None)


def create_shipment(db: Session, order_id: int, *, provider: str, parcel: Parcel, courier: str = "", awb: str = "",
                    tracking_url: str = "", courier_id: str | None = None, warehouse_id: int | None = None, actor: str = "system") -> tuple[Shipment, list[str]]:
    order = orders.lock(db, order_id)
    if order.status not in ("confirmed", "processing", "packed", "ready"):
        raise ApiError(409, "not_shippable", f"An order that is “{orders.LABELS[order.status]}” cannot be shipped.")
    if order.attention:
        raise ApiError(409, "needs_attention", f"Resolve this first: {order.attention}")
    if any(s.direction == "forward" and s.status != "cancelled" for s in order.shipments):
        raise ApiError(409, "already_shipped", "This order already has an active shipment.")
    if not (0 < parcel.weight_g <= 50000 and all(0 < d <= 200 for d in (parcel.length_cm, parcel.width_cm, parcel.height_cm))):
        raise ApiError(422, "bad_parcel", "Enter a weight up to 50 kg and sides up to 200 cm.")
    row = Shipment(order_id=order.id, provider=provider, weight_g=parcel.weight_g, length_cm=parcel.length_cm,
                   width_cm=parcel.width_cm, height_cm=parcel.height_cm, courier=courier, awb=awb or None, tracking_url=tracking_url)
    warnings: list[str] = []
    if provider == "manual":
        if not courier or not awb:
            raise ApiError(422, "awb_required", "Enter the courier name and the AWB printed on the label.")
        db.add(row)
    elif provider in carriers.PROVIDERS:
        if not carriers.configured(provider):
            raise ApiError(503, "carrier_not_configured", "Shiprocket is not connected. Add its API user on the server, or ship manually.")
        wh = db.get(Warehouse, warehouse_id) if warehouse_id else db.scalar(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.priority.desc()))
        try:
            res = carriers.PROVIDERS[provider].create(order, parcel, (wh.pickup_location if wh else "") or "Primary", courier_id)
        except ShippingError as e:
            raise ApiError(502, "carrier_error", str(e)) from e
        row.provider_order_id, row.provider_shipment_id, row.awb = res.provider_order_id, res.provider_shipment_id, res.awb
        row.courier, row.label_url, row.tracking_url, row.pickup_scheduled_for = res.courier, res.label_url, res.tracking_url, res.pickup
        warnings = res.warnings
        db.add(row)
    else:
        raise ApiError(422, "bad_provider", "Choose manual shipping or Shiprocket.")
    db.flush()
    for step in ("packed", "ready"):
        if step in orders.FLOW[order.status]:
            orders.transition(db, order, step, "Shipment created", actor)
    db.commit()
    return row, warnings


def apply_tracking(db: Session, shipment_id: int, status_text: str, points: list[TrackPoint], source: str, actor: str = "courier") -> str:
    """Idempotent, and never moves a shipment backwards when events arrive late or out of order."""
    row = db.scalars(select(Shipment).where(Shipment.id == shipment_id)).one()
    order = orders.lock(db, row.order_id)
    db.refresh(row, with_for_update={"of": Shipment})
    for p in points:
        db.execute(insert(TrackingEvent).values(shipment_id=row.id, status=p.status or "Update", location=p.location, description=p.description,
                                                occurred_at=p.occurred_at, source=source).on_conflict_do_nothing())
    new = normalise(status_text)
    if new and (RANK[new] > RANK[row.status] or {new, row.status} == {"ndr", "out_for_delivery"}) and row.status not in (
            "delivered", "rto_delivered", "cancelled"):
        row.status = new
        if row.direction == "forward":
            _advance_order(db, order, row, new, points, actor)
        elif new == "delivered":
            order.attention = "Return parcel delivered to the warehouse. Inspect it and record the result."
    db.commit()
    return row.status


def _advance_order(db: Session, order: Order, row: Shipment, new: str, points: list[TrackPoint], actor: str) -> None:
    what = f"{row.courier} {row.awb or ''}".strip()
    path = {"shipped": ["shipped"], "in_transit": ["shipped", "in_transit"], "out_for_delivery": ["shipped", "out_for_delivery"],
            "ndr": ["shipped"], "rto": ["shipped"], "rto_delivered": ["shipped", "returned"], "delivered": ["shipped"]}.get(new, [])
    before = order.status
    for step in path:
        if order.status != step and step in orders.FLOW[order.status]:
            orders.transition(db, order, step, what, actor)
    if before in orders.OPEN and order.status not in orders.OPEN:
        notify.order_event(db, order, "shipped", f"Order {order.number} has shipped", f"Your parcel is with {row.courier}. AWB: {row.awb}")
    if new == "out_for_delivery":
        notify.order_event(db, order, "out_for_delivery", f"Order {order.number} is out for delivery",
                           "Your parcel should reach you today, according to the courier.", key=str(utcnow().date()))
    elif new == "delivered":
        orders.mark_delivered(db, order, what, actor)
    elif new == "ndr":
        row.ndr_reason = (points[0].description if points else "Delivery attempt failed")[:200]
        notify.attention(db, order, f"Delivery attempt failed: {row.ndr_reason}")
        notify.order_event(db, order, "delivery_failed", f"We could not deliver order {order.number}",
                           "The courier could not complete the delivery. They will normally try again. Reply to this email if your address or phone number needs a correction.",
                           key=str(utcnow().date()))
    elif new in ("rto", "rto_delivered", "lost"):
        notify.attention(db, order, {"rto": "Parcel is returning to origin.", "rto_delivered": "Parcel came back. Inspect it, restock it and refund if prepaid.",
                                     "lost": "Courier reports the parcel lost or damaged."}[new])


def refresh(db: Session, row: Shipment) -> Shipment:
    if row.provider not in carriers.PROVIDERS or not row.awb or not carriers.configured(row.provider):
        return row
    try:
        status, points = carriers.PROVIDERS[row.provider].track(row.awb)
    except ShippingError as e:
        raise ApiError(502, "carrier_error", str(e)) from e
    apply_tracking(db, row.id, status, points, "poll")
    return row


def cancel_shipment(db: Session, row: Shipment, actor: str) -> None:
    if row.status not in ("created",):
        raise ApiError(409, "too_late", "The courier already has this parcel, so the shipment cannot be cancelled.")
    if row.provider in carriers.PROVIDERS and row.provider_order_id:
        try:
            carriers.PROVIDERS[row.provider].cancel(row.provider_order_id)
        except ShippingError as e:
            raise ApiError(502, "carrier_error", str(e)) from e
    row.status = "cancelled"
    order = orders.lock(db, row.order_id)
    orders.add_history(db, order, order.status, f"Shipment {row.awb or row.id} cancelled", actor)
    db.commit()


# --- returns -------------------------------------------------------------------------------------------------------
def request_return(db: Session, order: Order, items: list[tuple[int, int]], reason: str) -> ReturnRequest:
    from datetime import timedelta

    from ..models import ReturnItem
    order = orders.lock(db, order.id)
    if order.status != "delivered":
        raise ApiError(409, "not_returnable", "Only delivered orders can be returned, and only one return can be open at a time.")
    days = int(store_settings.get(db, "shipping")["return_window_days"])
    if order.delivered_at and utcnow() > order.delivered_at + timedelta(days=days):
        raise ApiError(409, "window_closed", f"The {days}-day return window for this order has closed.")
    lines = {i.id: i for i in order.items}
    ret = ReturnRequest(number=orders.new_number("RET"), order_id=order.id, reason=reason)
    for item_id, qty in items:
        line = lines.get(item_id)
        if not line or qty < 1 or qty > line.qty - line.returned_qty:
            raise ApiError(422, "bad_return", "Choose items and quantities from this order.")
        ret.items.append(ReturnItem(order_item_id=item_id, qty=qty))
    if not ret.items:
        raise ApiError(422, "bad_return", "Choose at least one item to return.")
    db.add(ret)
    orders.transition(db, order, "return_requested", reason, "customer")
    notify.order_event(db, order, "return_requested", f"Return {ret.number} received", "We will review your request and email you the next step.", key=ret.number)
    notify.staff(db, f"return:{ret.id}", f"Return request for {order.number}", f"{order.customer_name} wants to return items. Reason: {reason}", "/admin/returns")
    db.commit()
    return ret


def decide_return(db: Session, ret: ReturnRequest, approve: bool, note: str, actor: str) -> None:
    order = orders.lock(db, ret.order_id)
    db.refresh(ret, with_for_update={"of": ReturnRequest})
    if ret.status != "requested":
        raise ApiError(409, "already_decided", "This request was already decided.")
    ret.status, ret.staff_note = ("approved" if approve else "rejected"), note
    if ret.kind == "cancel":
        if approve:
            orders.cancel(db, order, f"Cancellation approved. {note}".strip(), actor)
        else:
            orders.add_history(db, order, order.status, f"Cancellation declined. {note}".strip(), actor)
            notify.order_event(db, order, "cancel_declined", f"We could not cancel order {order.number}", note or "The order is already being prepared. You can return it after delivery.", key=ret.number)
    else:
        orders.transition(db, order, "return_approved" if approve else "delivered", note, actor)
        notify.order_event(db, order, "return_status", f"Return {ret.number} {'approved' if approve else 'declined'}",
                           note or ("We will share the pickup details soon." if approve else "Please contact support if you have questions."), key=f"{ret.number}:{approve}")
    db.commit()


def schedule_reverse(db: Session, ret: ReturnRequest, actor: str) -> tuple[Shipment, list[str]]:
    order = orders.lock(db, ret.order_id)
    if ret.status != "approved" or ret.kind != "return":
        raise ApiError(409, "not_approved", "Approve the return before scheduling a pickup.")
    if not carriers.configured("shiprocket"):
        raise ApiError(503, "carrier_not_configured", "Reverse pickup needs Shiprocket. Without it, share your return address with the customer.")
    if db.scalar(select(Shipment.id).where(Shipment.return_id == ret.id, Shipment.status != "cancelled")):
        raise ApiError(409, "already_scheduled", "A pickup is already scheduled for this return.")
    pairs = [(db.get(Product, i.order_item.product_id), i.qty) for i in ret.items if i.order_item.product_id]
    parcel = parcel_for([(p, q) for p, q in pairs if p])
    wh = db.scalar(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.priority.desc()))
    try:
        res = carriers.PROVIDERS["shiprocket"].create_return(order, [(i.order_item, i.qty) for i in ret.items], parcel, wh, ret.number)
    except ShippingError as e:
        raise ApiError(502, "carrier_error", str(e)) from e
    row = Shipment(order_id=order.id, return_id=ret.id, direction="reverse", provider="shiprocket", provider_order_id=res.provider_order_id,
                   provider_shipment_id=res.provider_shipment_id, awb=res.awb, courier=res.courier, tracking_url=res.tracking_url,
                   weight_g=parcel.weight_g, length_cm=parcel.length_cm, width_cm=parcel.width_cm, height_cm=parcel.height_cm)
    db.add(row)
    orders.add_history(db, order, order.status, f"Reverse pickup arranged for {ret.number}", actor)
    db.commit()
    return row, res.warnings


def receive_return(db: Session, ret: ReturnRequest, dispositions: dict[int, str], warehouse_id: int, actor_id: int, actor: str) -> None:
    order = orders.lock(db, ret.order_id)
    db.refresh(ret, with_for_update={"of": ReturnRequest})
    if ret.status != "approved" or ret.kind != "return":
        raise ApiError(409, "not_approved", "Only an approved return can be received.")
    for item in ret.items:
        choice = dispositions.get(item.id)
        if choice not in ("restock", "damaged"):
            raise ApiError(422, "disposition_required", "Say whether each item can be restocked or is damaged.")
        item.disposition = choice
        line = db.get(OrderItem, item.order_item_id)
        line.returned_qty += item.qty
        if line.variant_id and db.get(ProductVariant, line.variant_id):
            inventory.adjust(db, line.variant_id, warehouse_id, item.qty, kind="return", bucket="on_hand" if choice == "restock" else "damaged",
                             reference=ret.number, actor_id=actor_id)
    ret.status = "received"
    orders.transition(db, order, "returned", f"{ret.number} received at the warehouse", actor)
    if order.attention.startswith("Return parcel"):
        order.attention = ""
    db.commit()


def point_now(status: str, location: str = "", note: str = "") -> TrackPoint:
    return TrackPoint(status=status, occurred_at=datetime.now(carriers.IST), location=location, description=note)
