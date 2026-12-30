from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..security.vault import Sealed, SealedJSON, finder
from .base import Base, Row
from .catalog import Product, ProductVariant
from .users import User


class Cart(Row, Base):
    __tablename__ = "carts"
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    coupon_code: Mapped[str | None] = mapped_column(String(40))
    expires_at: Mapped[datetime] = mapped_column(index=True)
    reminded_at: Mapped[datetime | None]
    items: Mapped[list["CartItem"]] = relationship(cascade="all, delete-orphan", order_by="CartItem.id", lazy="selectin")


class CartItem(Row, Base):
    __tablename__ = "cart_items"
    cart_id: Mapped[int] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    qty: Mapped[int]
    saved_for_later: Mapped[bool] = mapped_column(default=False)
    kit_config: Mapped[list[Any] | None] = mapped_column(JSONB)  # [{variant_id, qty}] for kits; validated against the kit on the server
    variant: Mapped[ProductVariant] = relationship(lazy="joined")
    __table_args__ = (CheckConstraint("qty > 0", name="qty"),)


class WishlistItem(Row, Base):
    __tablename__ = "wishlist_items"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    product: Mapped[Product] = relationship()
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)


class Coupon(Row, Base):
    __tablename__ = "coupons"
    code: Mapped[str] = mapped_column(String(40), unique=True)
    description: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(14))  # percent | fixed | free_shipping
    value: Mapped[Decimal] = mapped_column(default=0)
    max_discount: Mapped[Decimal | None]
    min_order: Mapped[Decimal] = mapped_column(default=0)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    first_order_only: Mapped[bool] = mapped_column(default=False)
    usage_limit: Mapped[int | None]
    per_customer_limit: Mapped[int | None]
    used_count: Mapped[int] = mapped_column(default=0)
    starts_at: Mapped[datetime | None]
    ends_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    __table_args__ = (CheckConstraint("value >= 0 AND (kind <> 'percent' OR value <= 100)", name="value"),
                      CheckConstraint("kind IN ('percent','fixed','free_shipping')", name="kind"))


class CouponRedemption(Row, Base):
    __tablename__ = "coupon_redemptions"
    coupon_id: Mapped[int] = mapped_column(ForeignKey("coupons.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    status: Mapped[str] = mapped_column(String(10), default="held")  # held | used | released


class Promotion(Row, Base):
    """Automatic discount: flash sale, festival sale, category sale or product sale."""
    __tablename__ = "promotions"
    name: Mapped[str] = mapped_column(String(100))
    label: Mapped[str] = mapped_column(String(40), default="Sale")
    kind: Mapped[str] = mapped_column(String(10), default="percent")  # percent | fixed
    value: Mapped[Decimal]
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    min_qty: Mapped[int] = mapped_column(default=1)
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    is_active: Mapped[bool] = mapped_column(default=True)
    __table_args__ = (CheckConstraint("ends_at > starts_at", name="dates"),
                      CheckConstraint("value > 0 AND (kind <> 'percent' OR value <= 90)", name="value"))


class ShippingRule(Row, Base):
    """Admin-set rates used when no live carrier rate is available."""
    __tablename__ = "shipping_rules"
    name: Mapped[str] = mapped_column(String(80))
    method: Mapped[str] = mapped_column(String(20), default="standard")
    state_codes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))  # empty = all India
    min_weight_g: Mapped[int] = mapped_column(default=0)
    max_weight_g: Mapped[int] = mapped_column(default=30000)
    base_rate: Mapped[Decimal]
    per_extra_500g: Mapped[Decimal] = mapped_column(default=0)
    cod_allowed: Mapped[bool] = mapped_column(default=True)
    est_days_min: Mapped[int | None]
    est_days_max: Mapped[int | None]
    priority: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)


class ShippingRestriction(Row, Base):
    __tablename__ = "shipping_restrictions"
    shipping_class: Mapped[str] = mapped_column(String(20))  # lithium | hazardous
    state_codes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))  # empty = everywhere
    pincode_prefixes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    message: Mapped[str] = mapped_column(String(200))
    block_cod_only: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)


class Order(Row, Base):
    __tablename__ = "orders"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True)
    access_token_hash: Mapped[str] = mapped_column(String(64))  # lets a guest open their own order
    status: Mapped[str] = mapped_column(String(24), index=True)
    payment_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    payment_method: Mapped[str] = mapped_column(String(12))  # razorpay | cod | offline
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str] = mapped_column(Sealed)
    phone_key: Mapped[str | None] = mapped_column(String(32), index=True)
    customer_name: Mapped[str] = mapped_column(String(120))
    company_name: Mapped[str] = mapped_column(String(160), default="")
    gstin: Mapped[str] = mapped_column(String(15), default="")
    shipping_address: Mapped[dict[str, Any]] = mapped_column(SealedJSON)  # the phone and street lines are encrypted
    billing_address: Mapped[dict[str, Any]] = mapped_column(SealedJSON)
    shipping_method: Mapped[str] = mapped_column(String(40), default="standard")
    shipping_meta: Mapped[dict[str, Any]] = mapped_column(default=dict)
    items_total: Mapped[Decimal]  # GST-inclusive, after product, tier and promotion pricing
    coupon_code: Mapped[str] = mapped_column(String(40), default="")
    coupon_discount: Mapped[Decimal] = mapped_column(default=0)
    points_redeemed: Mapped[int] = mapped_column(default=0)
    points_discount: Mapped[Decimal] = mapped_column(default=0)
    shipping_total: Mapped[Decimal] = mapped_column(default=0)
    cod_fee: Mapped[Decimal] = mapped_column(default=0)
    tax_total: Mapped[Decimal]  # included in grand_total
    grand_total: Mapped[Decimal]
    tax_breakup: Mapped[dict[str, Any]] = mapped_column(default=dict)
    attention: Mapped[str] = mapped_column(String(300), default="")
    internal_notes: Mapped[list[Any]] = mapped_column(default=list, server_default=text("'[]'::jsonb"))
    customer_note: Mapped[str] = mapped_column(String(500), default="")
    paid_at: Mapped[datetime | None]
    delivered_at: Mapped[datetime | None]
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan", order_by="OrderItem.id", lazy="selectin")
    history: Mapped[list["OrderStatusHistory"]] = relationship(order_by="OrderStatusHistory.id")
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.id")
    shipments: Mapped[list["Shipment"]] = relationship(order_by="Shipment.id")
    user: Mapped[User | None] = relationship()
    __table_args__ = (CheckConstraint("grand_total >= 0", name="total"),)

    @validates("phone")
    def _phone(self, _: str, value: str) -> str:
        self.phone_key = finder(value)
        return value


class OrderItem(Row, Base):
    """Prices, tax rate and product identity are copied here so later catalogue edits never change history."""
    __tablename__ = "order_items"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("product_variants.id", ondelete="SET NULL"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), index=True)
    kit_name: Mapped[str] = mapped_column(String(200), default="")
    name: Mapped[str] = mapped_column(String(330))
    sku: Mapped[str] = mapped_column(String(60))
    hsn_code: Mapped[str] = mapped_column(String(8), default="")
    qty: Mapped[int]
    returned_qty: Mapped[int] = mapped_column(default=0)
    list_price: Mapped[Decimal]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    discount: Mapped[Decimal] = mapped_column(default=0)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    taxable_value: Mapped[Decimal]
    tax_amount: Mapped[Decimal]
    line_total: Mapped[Decimal]
    unit_cost: Mapped[Decimal | None]
    __table_args__ = (CheckConstraint("qty > 0 AND returned_qty >= 0 AND returned_qty <= qty", name="qty"),)


class OrderStatusHistory(Row, Base):
    """Append only. A trigger in the first migration rejects UPDATE and DELETE."""
    __tablename__ = "order_status_history"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="order")  # order | payment
    from_status: Mapped[str] = mapped_column(String(24), default="")
    to_status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(String(300), default="")
    actor: Mapped[str] = mapped_column(String(120), default="system")


class Payment(Row, Base):
    __tablename__ = "payments"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), index=True)
    provider: Mapped[str] = mapped_column(String(12), default="razorpay")
    mode: Mapped[str] = mapped_column(String(10), default="test")  # test | live | simulator | offline
    provider_order_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="created", index=True)
    amount: Mapped[Decimal]
    refunded_amount: Mapped[Decimal] = mapped_column(default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    method: Mapped[str] = mapped_column(String(20), default="")
    error: Mapped[str] = mapped_column(String(300), default="")
    captured_at: Mapped[datetime | None]
    last_checked_at: Mapped[datetime | None]
    order: Mapped[Order] = relationship(back_populates="payments")
    __table_args__ = (CheckConstraint("refunded_amount >= 0 AND refunded_amount <= amount", name="refund_cap"),)


class PaymentEvent(Row, Base):
    """Every gateway event seen, keyed by the gateway's event id, so a replay is recorded once and applied once."""
    __tablename__ = "payment_events"
    event_id: Mapped[str] = mapped_column(String(80), unique=True)
    event_type: Mapped[str] = mapped_column(String(60))
    source: Mapped[str] = mapped_column(String(12), default="webhook")
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"), index=True)
    payload: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(String(12), default="received")  # received | processed | ignored | failed
    error: Mapped[str] = mapped_column(String(300), default="")


class Refund(Row, Base):
    __tablename__ = "refunds"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), index=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id", ondelete="RESTRICT"), index=True)
    return_id: Mapped[int | None] = mapped_column(ForeignKey("returns.id", ondelete="SET NULL"))
    provider_refund_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    amount: Mapped[Decimal]
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending | processed | failed | unknown
    reason: Mapped[str] = mapped_column(String(300), default="")
    error: Mapped[str] = mapped_column(String(300), default="")
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    __table_args__ = (CheckConstraint("amount > 0", name="amount"),)


class Shipment(Row, Base):
    __tablename__ = "shipments"
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), index=True)
    direction: Mapped[str] = mapped_column(String(8), default="forward")  # forward | reverse
    return_id: Mapped[int | None] = mapped_column(ForeignKey("returns.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(20))  # manual | shiprocket
    provider_order_id: Mapped[str | None] = mapped_column(String(60))
    provider_shipment_id: Mapped[str | None] = mapped_column(String(60), index=True)
    courier: Mapped[str] = mapped_column(String(80), default="")
    awb: Mapped[str | None] = mapped_column(String(60), index=True)
    tracking_url: Mapped[str] = mapped_column(String(300), default="")
    label_url: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(24), default="created")
    pickup_scheduled_for: Mapped[str] = mapped_column(String(60), default="")
    weight_g: Mapped[int]
    length_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1))
    width_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1))
    height_cm: Mapped[Decimal] = mapped_column(Numeric(7, 1))
    ndr_reason: Mapped[str] = mapped_column(String(200), default="")
    ndr_action: Mapped[str] = mapped_column(String(200), default="")
    eta: Mapped[date | None]
    events: Mapped[list["TrackingEvent"]] = relationship(order_by="TrackingEvent.occurred_at.desc()", lazy="selectin")
    order: Mapped[Order] = relationship(back_populates="shipments")


class TrackingEvent(Row, Base):
    __tablename__ = "tracking_events"
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(80))
    location: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    occurred_at: Mapped[datetime]
    source: Mapped[str] = mapped_column(String(12))  # webhook | poll | staff
    __table_args__ = (UniqueConstraint("shipment_id", "status", "occurred_at"),)


class NumberSequence(Base):
    __tablename__ = "number_sequences"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[int] = mapped_column(default=0)


class Invoice(Row, Base):
    __tablename__ = "invoices"
    number: Mapped[str] = mapped_column(String(16), unique=True)  # Rule 46: at most 16 characters, unique per FY
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), unique=True)
    invoice_date: Mapped[date]
    snapshot: Mapped[dict[str, Any]] = mapped_column(SealedJSON)  # everything printed on the invoice, frozen at issue
    taxable_value: Mapped[Decimal]
    cgst: Mapped[Decimal]
    sgst: Mapped[Decimal]
    igst: Mapped[Decimal]
    total: Mapped[Decimal]
    order: Mapped[Order] = relationship()


class CreditNote(Row, Base):
    __tablename__ = "credit_notes"
    number: Mapped[str] = mapped_column(String(16), unique=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="RESTRICT"), index=True)
    refund_id: Mapped[int | None] = mapped_column(ForeignKey("refunds.id", ondelete="SET NULL"), unique=True)
    note_date: Mapped[date]
    snapshot: Mapped[dict[str, Any]] = mapped_column(SealedJSON)
    taxable_value: Mapped[Decimal]
    cgst: Mapped[Decimal]
    sgst: Mapped[Decimal]
    igst: Mapped[Decimal]
    total: Mapped[Decimal]
    invoice: Mapped[Invoice] = relationship()


class ReturnRequest(Row, Base):
    __tablename__ = "returns"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="return")  # return | cancel
    status: Mapped[str] = mapped_column(String(12), default="requested", index=True)  # requested|approved|rejected|received|refunded
    reason: Mapped[str] = mapped_column(String(500))
    staff_note: Mapped[str] = mapped_column(String(500), default="")
    items: Mapped[list["ReturnItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    order: Mapped[Order] = relationship()


class ReturnItem(Row, Base):
    __tablename__ = "return_items"
    return_id: Mapped[int] = mapped_column(ForeignKey("returns.id", ondelete="CASCADE"), index=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"))
    qty: Mapped[int]
    disposition: Mapped[str] = mapped_column(String(10), default="")  # restock | damaged
    order_item: Mapped[OrderItem] = relationship(lazy="joined")


class LoyaltyTransaction(Row, Base):
    __tablename__ = "loyalty_transactions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    points: Mapped[int]
    reason: Mapped[str] = mapped_column(String(120))
    dedupe_key: Mapped[str] = mapped_column(String(80), unique=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))


class Quotation(Row, Base):
    __tablename__ = "quotations"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    kind: Mapped[str] = mapped_column(String(12), default="quote")  # quote | bulk | custom_kit
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    access_token_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="requested", index=True)
    name: Mapped[str] = mapped_column(String(120))
    organisation: Mapped[str] = mapped_column(String(160), default="")
    organisation_type: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str] = mapped_column(Sealed)
    gstin: Mapped[str] = mapped_column(String(15), default="")
    requirement: Mapped[str] = mapped_column(Text, default="")
    po_file: Mapped[str | None] = mapped_column(String(500))
    valid_until: Mapped[date | None]
    shipping_charge: Mapped[Decimal] = mapped_column(default=0)
    terms: Mapped[str] = mapped_column(Text, default="")
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    items: Mapped[list["QuotationItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class QuotationItem(Row, Base):
    __tablename__ = "quotation_items"
    quotation_id: Mapped[int] = mapped_column(ForeignKey("quotations.id", ondelete="CASCADE"), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="RESTRICT"))
    qty: Mapped[int]
    unit_price: Mapped[Decimal | None]
    variant: Mapped[ProductVariant] = relationship(lazy="joined")


Index("ix_orders_reporting", Order.payment_status, Order.created_at)
