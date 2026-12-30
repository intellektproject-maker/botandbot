"""Dashboard and report queries. Revenue counts captured payments and delivered COD, less refunds."""
import csv
import io
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, cast, func, or_, select
from sqlalchemy.dialects.postgresql import DATE
from sqlalchemy.orm import Session

from ..india import STATES
from ..models import (
    Category,
    CreditNote,
    InventoryLevel,
    InventoryTransaction,
    Invoice,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductVariant,
    Refund,
    SearchLog,
    User,
    Warehouse,
    utcnow,
)
from .invoicing import IST

SOLD = Order.status.not_in(["pending_payment", "payment_failed", "cancelled"])
DAY = cast(func.timezone("Asia/Kolkata", Order.created_at), DATE)


def bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return datetime.combine(start, time.min, IST), datetime.combine(end + timedelta(days=1), time.min, IST)


def dashboard(db: Session, start: date, end: date) -> dict[str, Any]:
    a, b = bounds(start, end)
    span = and_(Order.created_at >= a, Order.created_at < b)
    today_a, today_b = bounds(utcnow().astimezone(IST).date(), utcnow().astimezone(IST).date())

    def total(*w: Any) -> tuple[Decimal, int]:
        s, n = db.execute(select(func.coalesce(func.sum(Order.grand_total), 0), func.count()).where(SOLD, *w)).one()
        return s, n
    sales, count = total(span)
    refunds = db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(Refund.status.in_(["processed", "pending"]), Refund.created_at >= a, Refund.created_at < b))
    received = db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "captured", Payment.captured_at >= a, Payment.captured_at < b))
    by_status = dict(db.execute(select(Order.status, func.count()).where(span).group_by(Order.status)).all())
    free = func.coalesce(func.sum(InventoryLevel.on_hand - InventoryLevel.reserved), 0)
    levels = (select(ProductVariant.id, ProductVariant.sku, Product.name, ProductVariant.low_stock_threshold.label("low"), free.label("free")).join(Product).outerjoin(InventoryLevel, InventoryLevel.variant_id == ProductVariant.id)
              .where(Product.status == "active", Product.kind == "simple", ProductVariant.is_active).group_by(ProductVariant.id, Product.id)).subquery()
    low = db.execute(select(levels).where(levels.c.free > 0, levels.c.free <= levels.c.low).order_by(levels.c.free).limit(12)).mappings().all()
    out_n = db.scalar(select(func.count()).select_from(levels).where(levels.c.free <= 0))
    low_n = db.scalar(select(func.count()).select_from(levels).where(levels.c.free > 0, levels.c.free <= levels.c.low))
    daily = {d: (s, n) for d, s, n in db.execute(select(DAY, func.sum(Order.grand_total), func.count()).where(SOLD, span).group_by(DAY)).all()}
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    state = Order.shipping_address["state_code"].astext
    best = db.execute(select(OrderItem.name, func.sum(OrderItem.qty), func.sum(OrderItem.line_total)).join(Order).where(SOLD, span).group_by(OrderItem.name).order_by(func.sum(OrderItem.line_total).desc()).limit(8)).all()
    top = Category.__table__.alias("top")
    cats = db.execute(select(func.coalesce(top.c.name, Category.name), func.sum(OrderItem.line_total)).select_from(OrderItem).join(Order).join(Product, Product.id == OrderItem.product_id).join(Category, Category.id == Product.category_id)
                      .outerjoin(top, top.c.id == Category.parent_id).where(SOLD, span).group_by(func.coalesce(top.c.name, Category.name)).order_by(func.sum(OrderItem.line_total).desc()).limit(8)).all()
    methods = db.execute(select(Order.payment_method, func.count(), func.sum(Order.grand_total)).where(SOLD, span).group_by(Order.payment_method)).all()
    attention = db.scalars(select(Order).where(Order.attention != "").order_by(Order.id.desc()).limit(10)).all()
    return {"sales": sales, "orders": count, "average_order": sales / count if count else 0, "revenue": received - refunds, "received": received, "refunds": refunds, "today_sales": total(Order.created_at >= today_a, Order.created_at < today_b)[0],
            "pending": sum(by_status.get(s, 0) for s in ("pending_payment", "payment_failed")), "to_pack": db.scalar(select(func.count()).select_from(Order).where(Order.status.in_(["confirmed", "processing"]))),
            "shipped": sum(by_status.get(s, 0) for s in ("shipped", "in_transit", "out_for_delivery")), "delivered": by_status.get("delivered", 0),
            "new_customers": db.scalar(select(func.count()).select_from(User).where(User.is_staff.is_(False), User.created_at >= a, User.created_at < b)), "low_stock_count": low_n, "out_of_stock_count": out_n,
            "low_stock": [dict(r) for r in low], "daily": [{"date": d, "sales": daily.get(d, (0, 0))[0], "orders": daily.get(d, (0, 0))[1]} for d in days],
            "by_state": [{"state": STATES.get(s, s), "sales": v, "orders": n} for s, v, n in db.execute(select(state, func.sum(Order.grand_total), func.count()).where(SOLD, span).group_by(state).order_by(func.sum(Order.grand_total).desc()).limit(10)).all()],
            "best_sellers": [{"name": n, "qty": q, "sales": s} for n, q, s in best], "by_category": [{"category": n, "sales": s} for n, s in cats], "payments": [{"method": m, "orders": n, "sales": s} for m, n, s in methods],
            "attention": [{"number": o.number, "message": o.attention} for o in attention]}


def search_insights(db: Session, days: int = 30) -> dict[str, Any]:
    since = utcnow() - timedelta(days=days)

    def top(*w: Any) -> list[dict[str, Any]]:
        return [{"query": q, "count": n, "results": r} for q, n, r in db.execute(select(SearchLog.query, func.count(), func.max(SearchLog.result_count)).where(SearchLog.created_at > since, *w).group_by(SearchLog.query).order_by(func.count().desc()).limit(25))]
    return {"top": top(), "no_results": top(SearchLog.result_count == 0)}


def slow_stock(db: Session, days: int = 60) -> list[dict[str, Any]]:
    since = utcnow() - timedelta(days=days)
    sold = (select(OrderItem.variant_id, func.sum(OrderItem.qty).label("sold")).join(Order).where(SOLD, Order.created_at > since).group_by(OrderItem.variant_id)).subquery()
    held = (select(InventoryLevel.variant_id, func.sum(InventoryLevel.on_hand).label("stock")).group_by(InventoryLevel.variant_id)).subquery()
    rows = db.execute(select(Product.name, ProductVariant.sku, held.c.stock, func.coalesce(sold.c.sold, 0), func.coalesce(ProductVariant.cost_price, 0) * held.c.stock).select_from(ProductVariant).join(Product).join(held, held.c.variant_id == ProductVariant.id)
                      .outerjoin(sold, sold.c.variant_id == ProductVariant.id).where(held.c.stock > 0).order_by((held.c.stock / (func.coalesce(sold.c.sold, 0) + 1)).desc()).limit(25)).all()
    return [{"name": n, "sku": s, "stock": st, "sold": q, "value_at_cost": v} for n, s, st, q, v in rows]


def bundles(db: Session) -> list[dict[str, Any]]:
    """Pairs that really are bought together."""
    a, b, pa, pb = OrderItem.__table__.alias("a"), OrderItem.__table__.alias("b"), Product.__table__.alias("pa"), Product.__table__.alias("pb")
    rows = db.execute(select(pa.c.name, pb.c.name, func.count(func.distinct(a.c.order_id))).select_from(a.join(b, and_(a.c.order_id == b.c.order_id, a.c.product_id < b.c.product_id)).join(pa, pa.c.id == a.c.product_id).join(pb, pb.c.id == b.c.product_id))
                      .where(or_(a.c.kit_name == "", b.c.kit_name == "")).group_by(pa.c.name, pb.c.name).having(func.count() > 1).order_by(func.count().desc()).limit(15)).all()
    return [{"a": x, "b": y, "orders": n} for x, y, n in rows]


REPORTS = {"orders": "Orders", "sales-by-product": "Sales by product", "gst": "GST invoices", "credit-notes": "Credit notes", "payments": "Payments and refunds", "inventory": "Stock on hand", "stock-movements": "Stock movements", "customers": "Customers"}


def report(db: Session, name: str, start: date, end: date, costs: bool) -> tuple[list[str], list[list[Any]]]:
    a, b = bounds(start, end)

    def local(d: datetime | None) -> str:
        return d.astimezone(IST).strftime("%Y-%m-%d %H:%M") if d else ""
    if name == "orders":
        rows = db.scalars(select(Order).where(Order.created_at >= a, Order.created_at < b).order_by(Order.id)).all()
        return (["Order", "Date", "Status", "Payment", "Method", "Customer", "Email", "State", "Items", "Discount", "Shipping", "GST", "Total"],
                [[o.number, local(o.created_at), o.status, o.payment_status, o.payment_method, o.customer_name, o.email, STATES.get(o.shipping_address["state_code"]), sum(i.qty for i in o.items), o.coupon_discount + o.points_discount, o.shipping_total, o.tax_total, o.grand_total] for o in rows])
    if name == "sales-by-product":
        q = select(OrderItem.sku, OrderItem.name, func.sum(OrderItem.qty), func.sum(OrderItem.taxable_value), func.sum(OrderItem.tax_amount), func.sum(OrderItem.line_total), func.sum(OrderItem.taxable_value - func.coalesce(OrderItem.unit_cost, 0) * OrderItem.qty), func.bool_and(OrderItem.unit_cost.is_not(None))).join(Order).where(SOLD, Order.created_at >= a, Order.created_at < b).group_by(OrderItem.sku, OrderItem.name).order_by(func.sum(OrderItem.line_total).desc())
        rows = db.execute(q).all()
        return (["SKU", "Product", "Qty", "Taxable", "GST", "Total"] + (["Margin before overheads"] if costs else []), [list(r[:6]) + ([r[6] if r[7] else "cost missing"] if costs else []) for r in rows])
    if name in ("gst", "credit-notes"):
        model, when = (Invoice, Invoice.invoice_date) if name == "gst" else (CreditNote, CreditNote.note_date)
        docs = db.scalars(select(model).where(when >= start, when <= end).order_by(model.id)).all()
        return (["Number", "Date", "Customer", "GSTIN", "Place of supply", "HSN", "GST rate", "Taxable", "CGST", "SGST/UTGST", "IGST", "Total"],
                [[d.number, getattr(d, "invoice_date", None) or d.note_date, d.snapshot["customer"]["company"] or d.snapshot["customer"]["name"], d.snapshot["customer"]["gstin"], d.snapshot["place_of_supply"], ln["hsn"], ln["rate"], ln["taxable"], ln["cgst"], ln["sgst"], ln["igst"], ln["total"]]
                 for d in docs for ln in d.snapshot["lines"]])
    if name == "payments":
        pays = db.execute(select(Payment, Order.number).join(Order).where(Payment.created_at >= a, Payment.created_at < b).order_by(Payment.id)).all()
        return (["Order", "Created", "Provider", "Mode", "Payment ID", "Status", "Method", "Amount", "Refunded", "Captured"], [[n, local(p.created_at), p.provider, p.mode, p.provider_payment_id, p.status, p.method, p.amount, p.refunded_amount, local(p.captured_at)] for p, n in pays])
    if name == "inventory":
        rows = db.execute(select(ProductVariant.sku, Product.name, Warehouse.code, InventoryLevel.on_hand, InventoryLevel.reserved, InventoryLevel.damaged, InventoryLevel.returned, ProductVariant.cost_price).select_from(InventoryLevel).join(ProductVariant).join(Product).join(Warehouse).order_by(ProductVariant.sku)).all()
        return (["SKU", "Product", "Warehouse", "On hand", "Reserved", "Damaged", "Returned"] + (["Unit cost"] if costs else []), [list(r)[:7] + ([r[7]] if costs else []) for r in rows])
    if name == "stock-movements":
        rows = db.execute(select(InventoryTransaction, ProductVariant.sku, Warehouse.code).join(ProductVariant).join(Warehouse, Warehouse.id == InventoryTransaction.warehouse_id).where(InventoryTransaction.created_at >= a, InventoryTransaction.created_at < b).order_by(InventoryTransaction.id)).all()
        return (["Date", "SKU", "Warehouse", "Type", "Stock", "Qty", "Reference", "Note"], [[local(t.created_at), s, w, t.kind, t.bucket, t.qty, t.reference, t.note] for t, s, w in rows])
    rows = db.execute(select(User.name, User.email, User.phone, User.account_type, User.created_at, func.count(Order.id), func.coalesce(func.sum(case((SOLD, Order.grand_total), else_=0)), 0)).outerjoin(Order, Order.user_id == User.id).where(User.is_staff.is_(False), User.created_at < b).group_by(User.id).order_by(User.id)).all()
    return (["Name", "Email", "Phone", "Type", "Joined", "Orders", "Spent"], [[n, e, p, t, local(c), o, s] for n, e, p, t, c, o, s in rows])


def safe_cell(v: Any) -> Any:
    """Stop spreadsheet formula injection from customer-supplied text, and drop control characters, which Excel files cannot hold."""
    s = "" if v is None else re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v))
    return "'" + s if s and s[0] in "=+-@\t\r" and not s.lstrip("-").replace(".", "", 1).isdigit() else (v if isinstance(v, (int, float, Decimal)) else s)


def to_csv(head: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerows([[safe_cell(c) for c in r] for r in rows])
    return "\ufeff".encode() + buf.getvalue().encode()


def to_xlsx(head: list[str], rows: list[list[Any]]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.append(head)
    for r in rows:
        ws.append([float(c) if isinstance(c, Decimal) else safe_cell(c) for c in r])
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


